from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFrame,
                             QLineEdit, QPushButton, QLabel, QMessageBox,
                             QComboBox, QSizePolicy, QScrollArea,
                             QGraphicsDropShadowEffect)
from PyQt6.QtCore import pyqtSignal, Qt, QThread, pyqtSlot
from PyQt6.QtGui import QColor

from data.db import (last_email_send_error, user_exists_by_username,
                      request_signup_otp, verify_signup_otp, finalize_signup)
from widget import lumi_dialog   # 앱 공통 루미 팝업(QMessageBox/QInputDialog 대신)
import calendar
from datetime import date

EMAIL_AUTH_AVAILABLE = True  # Supabase가 직접 코드 발송을 처리 (항상 사용 가능)


def get_stylesheet(is_dark: bool) -> str:
    if is_dark:
        bg = "#221D40"; card = "#28224B"; text = "#E8EAF0"
        sub = "#6B7280"; inp = "#2F2959"; brd = "#3A3366"
        acc = "#B7A6FF"; b2bg = "#2F2959"; b2tx = "#9CA3AF"; b2hv = "#3A3366"
        cbg = "#2F2959"
    else:
        bg = "#F3EEFF"; card = "#FFFFFF"; text = "#221D40"
        sub = "#6B7280"; inp = "#F8F9FC"; brd = "#E5E7EB"
        acc = "#8B78EE"; b2bg = "#F3F4F6"; b2tx = "#374151"; b2hv = "#E5E7EB"
        cbg = "#F8F9FC"

    return f"""
        QWidget   {{ background: transparent; }}
        QFrame#Root {{ background-color: {bg}; border: none; border-radius: 0px; }}
        QFrame#Card {{
            background-color: {card};
            border-radius: 22px;
            border: 1px solid {brd};
        }}
        QScrollArea {{ background: transparent; border: none; }}
        QScrollArea > QWidget > QWidget {{ background: transparent; }}
        QScrollBar:vertical {{
            background: transparent; width: 4px; margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: {brd}; border-radius: 2px; min-height: 20px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
        QFrame#Sep  {{ background-color: {brd}; max-height: 1px; border: none; }}
        QLabel      {{ background: transparent; border: none; color: {text}; }}
        QLabel#H1   {{ font-size: 17px; font-weight: 700; color: {text}; }}
        QLabel#Sub  {{ font-size: 11px; color: {sub}; }}
        QLabel#Lbl  {{ font-size: 10px; font-weight: 600; color: {sub}; letter-spacing: 0.6px; }}
        QLabel#Err  {{ font-size: 11px; color: #F87171; }}
        QLabel#Ok   {{ font-size: 11px; color: {acc}; }}
        QLabel#At   {{ font-size: 13px; color: {sub}; font-weight: 500; }}
        QLineEdit {{
            background-color: {inp}; color: {text};
            border: 1px solid {brd}; border-radius: 12px;
            padding: 8px 11px; font-size: 12px;
        }}
        QLineEdit:focus {{ border: 1px solid {acc}; background-color: {card}; }}
        QComboBox {{
            background-color: {cbg}; color: {text};
            border: 1px solid {brd}; border-radius: 12px;
            padding: 7px 10px; font-size: 12px; min-height: 20px;
        }}
        QComboBox:focus {{ border: 1px solid {acc}; }}
        QComboBox::drop-down {{ border: none; width: 20px; }}
        QComboBox QAbstractItemView {{
            background-color: {card}; color: {text};
            border: 1px solid {brd};
            selection-background-color: {acc};
            selection-color: #1A1731;
            padding: 2px;
        }}
        QPushButton#P {{
            background-color: {acc}; color: #1A1731;
            border: none; border-radius: 12px;
            padding: 8px; font-size: 13px; font-weight: 700; min-height: 34px;
        }}
        QPushButton#P:hover  {{ background-color: {'#A08FF3' if is_dark else '#7A66E0'}; }}
        QPushButton#Cancel {{
            background-color: {b2bg}; color: {b2tx};
            border: 1px solid {brd}; border-radius: 12px;
            padding: 8px; font-size: 13px; font-weight: 600; min-height: 34px;
        }}
        QPushButton#Cancel:hover {{ background-color: {b2hv}; }}
        QPushButton#BtnCheck {{
            background-color: {'#2C2656' if is_dark else '#EDE6FF'};
            color: {acc};
            border: 1px solid {acc}; border-radius: 12px;
            padding: 7px 10px; font-size: 11px; font-weight: 600;
            min-height: 32px; min-width: 72px;
        }}
        QPushButton#BtnCheck:hover {{
            background-color: {'#3A3170' if is_dark else '#DCD0FF'};
        }}
        QPushButton#L {{
            background: transparent; color: {acc};
            border: none; padding: 1px 3px;
            font-size: 12px; font-weight: 600; min-height: 20px;
        }}
        QPushButton#L:hover {{ color: {'#C9BCFF' if is_dark else '#6A56D0'}; }}
    """


class EmailSendThread(QThread):
    done = pyqtSignal(bool, str)

    def __init__(self, email):
        super().__init__()
        self.email = email

    def run(self):
        # 스레드 안에서 예외가 새어 나가면 PyQt가 앱 전체를 강제 종료하므로 여기서 잡는다
        try:
            ok = request_signup_otp(self.email)
            msg = "" if ok else (last_email_send_error() or "인증코드 발송에 실패했습니다.")
        except Exception as e:
            ok, msg = False, str(e)
        self.done.emit(ok, msg)


class SignupWidget(QWidget):
    signup_success = pyqtSignal()
    go_login       = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._email_verified = False
        self._signup_token = None
        self._code_email = ""   # 인증코드를 보낸 이메일 — 보낸 뒤 입력칸을 고쳐도 이 주소로 확인한다
        self._send_thread = None
        self._gen = 0         # 입력을 초기화할 때마다 올린다 — 그 전에 보낸 요청의 결과는 버린다
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()
        self.update_theme(True)

    def _build_ui(self):
        rl = QVBoxLayout(self)
        rl.setContentsMargins(0, 0, 0, 0)

        self.root = QFrame(); self.root.setObjectName("Root")
        self.root.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.root.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        rl.addWidget(self.root)

        # 창이 카드보다 낮아도 잘리지 않게, 카드 전체를 스크롤 영역 안에 둔다
        root_lay = QVBoxLayout(self.root); root_lay.setContentsMargins(0, 0, 0, 0)
        page_scroll = QScrollArea(); page_scroll.setWidgetResizable(True)
        page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page_scroll.viewport().setAutoFillBackground(False)
        page = QWidget(); page.setObjectName("AuthPage")
        cl = QVBoxLayout(page)
        cl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.setContentsMargins(20, 20, 20, 20)
        page_scroll.setWidget(page)
        root_lay.addWidget(page_scroll)

        self.card = QFrame(); self.card.setObjectName("Card")
        self.card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.card.setFixedWidth(390)
        sh = QGraphicsDropShadowEffect()
        sh.setBlurRadius(28); sh.setOffset(0, 6)
        sh.setColor(QColor(0, 0, 0, 50))
        self.card.setGraphicsEffect(sh)

        card_outer = QVBoxLayout(self.card)
        card_outer.setContentsMargins(0, 0, 0, 0)
        card_outer.setSpacing(0)


        inner = self.card
        L = card_outer
        L.setContentsMargins(26, 26, 26, 26)
        L.setSpacing(0)

        # 제목
        t = QLabel("회원가입"); t.setObjectName("H1"); L.addWidget(t)
        s = QLabel("계정을 만들고 루미를 시작하세요")
        s.setObjectName("Sub"); L.addWidget(s)
        L.addSpacing(18)

        # 아이디 + 중복확인
        self._lbl(L, "아이디"); L.addSpacing(4)
        r_id = QHBoxLayout(); r_id.setSpacing(6)
        self.input_id = QLineEdit()
        self.input_id.setPlaceholderText("6~20자 입력")
        r_id.addWidget(self.input_id)
        self.btn_check = QPushButton("중복확인")
        self.btn_check.setObjectName("BtnCheck")
        self.btn_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_check.clicked.connect(self._check_id)
        r_id.addWidget(self.btn_check)
        L.addLayout(r_id)
        self.msg_id = self._msg(); L.addWidget(self.msg_id)
        L.addSpacing(11)

        # 비밀번호
        self._lbl(L, "비밀번호"); L.addSpacing(4)
        self.input_pw = QLineEdit()
        self.input_pw.setPlaceholderText("영문·숫자·특수문자 포함 8~20자")
        self.input_pw.setEchoMode(QLineEdit.EchoMode.Password)
        from widget.auth_style import add_eye_toggle; add_eye_toggle(self.input_pw)
        L.addWidget(self.input_pw)
        self.msg_pw = self._msg(); L.addWidget(self.msg_pw)
        L.addSpacing(11)

        # 비밀번호 확인
        self._lbl(L, "비밀번호 확인"); L.addSpacing(4)
        self.input_pw2 = QLineEdit()
        self.input_pw2.setPlaceholderText("비밀번호 재입력")
        self.input_pw2.setEchoMode(QLineEdit.EchoMode.Password)
        from widget.auth_style import add_eye_toggle; add_eye_toggle(self.input_pw2)
        L.addWidget(self.input_pw2)
        self.msg_pw2 = self._msg(); L.addWidget(self.msg_pw2)
        L.addSpacing(11)

        # 이름
        self._lbl(L, "이름"); L.addSpacing(4)
        self.input_name = QLineEdit()
        self.input_name.setPlaceholderText("실명 입력")
        L.addWidget(self.input_name)
        L.addSpacing(11)

        # 휴대폰번호
        self._lbl(L, "휴대폰번호"); L.addSpacing(4)
        self.input_phone = QLineEdit()
        self.input_phone.setPlaceholderText("'-' 제외 11자리")
        L.addWidget(self.input_phone)
        L.addSpacing(11)

        # 이메일
        self._lbl(L, "이메일"); L.addSpacing(4)
        r_em = QHBoxLayout(); r_em.setSpacing(6)
        self.input_email = QLineEdit()
        self.input_email.setPlaceholderText("이메일 주소")
        r_em.addWidget(self.input_email, 5)
        at = QLabel("@"); at.setObjectName("At")
        at.setFixedWidth(16); at.setAlignment(Qt.AlignmentFlag.AlignCenter)
        r_em.addWidget(at)
        self.combo_domain = QComboBox()
        self.combo_domain.addItems([
            "naver.com", "gmail.com", "daum.net", "kakao.com",
            "nate.com", "hanmail.net", "yahoo.com", "직접입력"
        ])
        self.combo_domain.currentTextChanged.connect(
            lambda t: self.input_domain_custom.setVisible(t == "직접입력")
        )
        r_em.addWidget(self.combo_domain, 5)
        L.addLayout(r_em)

        self.input_domain_custom = QLineEdit()
        self.input_domain_custom.setPlaceholderText("도메인 직접 입력")
        self.input_domain_custom.setVisible(False)
        L.addWidget(self.input_domain_custom)
        L.addSpacing(6)

        # 인증코드 발송 버튼
        self.btn_send_code = QPushButton("인증코드 발송")
        self.btn_send_code.setObjectName("BtnCheck")
        self.btn_send_code.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_send_code.clicked.connect(self._send_email_code)
        if not EMAIL_AUTH_AVAILABLE:
            self.btn_send_code.setEnabled(False)
        L.addWidget(self.btn_send_code)
        self.msg_email = self._msg(); L.addWidget(self.msg_email)
        L.addSpacing(6)

        # 인증코드 입력 + 확인
        r_code = QHBoxLayout(); r_code.setSpacing(6)
        self.input_code = QLineEdit()
        self.input_code.setPlaceholderText("이메일로 받은 인증코드")
        self.input_code.setMaxLength(10)   # 자릿수는 Supabase 설정(6~10자리)을 따른다
        r_code.addWidget(self.input_code)
        self.btn_verify_code = QPushButton("확인")
        self.btn_verify_code.setObjectName("BtnCheck")
        self.btn_verify_code.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_verify_code.clicked.connect(self._verify_email_code)
        r_code.addWidget(self.btn_verify_code)
        L.addLayout(r_code)
        self.msg_code = self._msg(); L.addWidget(self.msg_code)
        L.addSpacing(11)

        # 생년월일
        self._lbl(L, "생년월일"); L.addSpacing(4)
        r_bd = QHBoxLayout(); r_bd.setSpacing(6)
        self.combo_y = QComboBox(); self.combo_y.addItem("년도")
        for y in range(date.today().year, 1919, -1): self.combo_y.addItem(str(y))
        r_bd.addWidget(self.combo_y, 3)
        self.combo_m = QComboBox(); self.combo_m.addItem("월")
        for m in range(1, 13): self.combo_m.addItem(str(m))
        r_bd.addWidget(self.combo_m, 2)
        self.combo_d = QComboBox(); self.combo_d.addItem("일")
        for d in range(1, 32): self.combo_d.addItem(str(d))
        r_bd.addWidget(self.combo_d, 2)
        # 년·월을 바꾸면 그 달에 있는 날까지만 고를 수 있게 한다 (2월 31일 같은 날짜 방지)
        self.combo_y.currentIndexChanged.connect(self._refresh_days)
        self.combo_m.currentIndexChanged.connect(self._refresh_days)
        L.addLayout(r_bd)
        L.addSpacing(18)

        # 가입/취소 버튼
        r_btn = QHBoxLayout(); r_btn.setSpacing(8)
        self.btn_signup = QPushButton("가입하기"); self.btn_signup.setObjectName("P")
        self.btn_signup.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_signup.clicked.connect(self._handle_signup)
        r_btn.addWidget(self.btn_signup)
        btn_cl = QPushButton("취소"); btn_cl.setObjectName("Cancel")
        btn_cl.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cl.clicked.connect(self.go_login)
        r_btn.addWidget(btn_cl)
        L.addLayout(r_btn)
        L.addSpacing(12)

        r_li = QHBoxLayout(); r_li.setSpacing(4)
        lbl = QLabel("이미 계정이 있으신가요?"); lbl.setObjectName("Sub")
        r_li.addWidget(lbl)
        b = QPushButton("로그인"); b.setObjectName("L")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(self.go_login)
        r_li.addWidget(b); r_li.addStretch()
        L.addLayout(r_li)

        cl.addWidget(self.card)

    def _refresh_days(self):
        yr, mo = self.combo_y.currentText(), self.combo_m.currentText()
        if not mo.isdigit():
            last = 31
        else:
            year = int(yr) if yr.isdigit() else 2000   # 년도를 안 골랐으면 윤년 기준(2월 29일까지)
            last = calendar.monthrange(year, int(mo))[1]
        cur = self.combo_d.currentIndex()   # 0 = "일"
        self.combo_d.blockSignals(True)
        while self.combo_d.count() - 1 > last:
            self.combo_d.removeItem(self.combo_d.count() - 1)
        while self.combo_d.count() - 1 < last:
            self.combo_d.addItem(str(self.combo_d.count()))
        self.combo_d.setCurrentIndex(min(cur, last))
        self.combo_d.blockSignals(False)

    def _lbl(self, layout, text):
        l = QLabel(text); l.setObjectName("Lbl"); layout.addWidget(l)

    def _msg(self):
        l = QLabel(""); l.setObjectName("Err"); return l

    def _set_msg(self, lbl, text, ok=False):
        lbl.setText(text)
        lbl.setStyleSheet(
            f"color: {'#B7A6FF' if ok else '#F87171'}; font-size: 11px; background: transparent;"
        )

    def _get_email(self):
        eid = self.input_email.text().strip()
        dom = (self.input_domain_custom.text().strip()
               if self.combo_domain.currentText() == "직접입력"
               else self.combo_domain.currentText())
        return f"{eid}@{dom}" if eid and dom else ""

    def _run(self, fn, on_done):
        from widget.auth_style import run_in_background
        run_in_background(self, fn, on_done)

    def _check_id(self):
        uid = self.input_id.text().strip()
        if not uid:
            self._set_msg(self.msg_id, "아이디를 입력하세요."); return
        if not (6 <= len(uid) <= 20):
            self._set_msg(self.msg_id, "6~20자로 입력하세요."); return
        self.btn_check.setEnabled(False)
        self._set_msg(self.msg_id, "확인하고 있어요...", ok=True)
        self._run(lambda: user_exists_by_username(uid), lambda exists: self._on_check_id(uid, exists))

    def _on_check_id(self, uid, exists):
        self.btn_check.setEnabled(True)
        if uid != self.input_id.text().strip():   # 확인하는 사이에 아이디를 고쳤다
            self.msg_id.setText(""); return
        if exists is None or isinstance(exists, Exception):
            self._set_msg(self.msg_id, "확인하지 못했어요. 인터넷 연결을 확인하세요.")
        elif exists:
            self._set_msg(self.msg_id, "이미 사용 중인 아이디입니다.")
        else:
            self._set_msg(self.msg_id, "사용 가능한 아이디입니다.", ok=True)

    def _send_email_code(self):
        email = self._get_email()
        if not email or "." not in email.split("@")[-1]:
            self._set_msg(self.msg_email, "올바른 이메일 주소를 입력하세요."); return
        # 이미 가입된 이메일인지는 여기서 알 수 없다 — 로그인 없이 묻는 조회는 보안 점검(2026-11-03)
        # 으로 막았다. 가입된 이메일이면 코드 확인이 실패하므로 그때 안내한다(_verify_email_code).
        self._code_email = email
        self._email_verified = False
        self._signup_token = None
        self.msg_code.setText("")
        self.btn_send_code.setEnabled(False)
        self.btn_send_code.setText("발송 중...")
        self._set_msg(self.msg_email, "인증코드를 발송하고 있습니다...", ok=True)

        self._send_thread = EmailSendThread(email)
        self._send_thread.done.connect(self._on_send_done)
        self._send_thread.start()

    @pyqtSlot(bool, str)
    def _on_send_done(self, ok, msg):
        self.btn_send_code.setEnabled(True)
        self.btn_send_code.setText("인증코드 재발송" if ok else "인증코드 발송")
        if ok:
            self._set_msg(self.msg_email, "✓ 인증코드가 발송되었습니다. (1시간 안에 입력)", ok=True)
        else:
            self._set_msg(self.msg_email, msg)

    def _verify_email_code(self):
        email = self._code_email or self._get_email()
        code  = self.input_code.text().strip()
        if not code:
            self._set_msg(self.msg_code, "인증코드를 입력하세요."); return
        if not code.isdigit() or not (6 <= len(code) <= 10):
            self._set_msg(self.msg_code, "메일에 적힌 숫자 인증코드를 그대로 입력하세요."); return

        self.btn_verify_code.setEnabled(False)
        self._set_msg(self.msg_code, "확인하고 있어요...", ok=True)
        self._run(lambda: verify_signup_otp(email, code), self._on_verify_code)

    def _on_verify_code(self, token):
        self.btn_verify_code.setEnabled(True)
        if isinstance(token, Exception):
            token = None
        if token:
            self._email_verified = True
            self._signup_token = token
            self._set_msg(self.msg_code, "✓ 이메일 인증이 완료되었습니다.", ok=True)
            self.btn_send_code.setEnabled(False)
            self.btn_verify_code.setEnabled(False)
            self.input_code.setEnabled(False)
        else:
            self._email_verified = False
            self._signup_token = None
            # 이미 가입된 이메일로 코드를 받으면 가입용이 아닌 로그인용 코드가 와서 여기서 실패한다
            self._set_msg(self.msg_code,
                          "인증코드가 맞지 않거나 만료됐어요.\n"
                          "이미 가입한 이메일이면 로그인하거나 아이디 찾기를 이용하세요.")
            self.msg_code.setWordWrap(True)

    def _handle_signup(self):
        uid   = self.input_id.text().strip()
        pw    = self.input_pw.text()
        pw2   = self.input_pw2.text()
        name  = self.input_name.text().strip()
        phone = self.input_phone.text().strip()
        email = self._get_email()
        yr, mo, dy = (self.combo_y.currentText(),
                      self.combo_m.currentText(),
                      self.combo_d.currentText())

        if not (6 <= len(uid) <= 20):
            self._set_msg(self.msg_id, "아이디는 6~20자로 입력하세요."); return
        self.msg_id.setText("")

        ok, err = self._val_pw(pw)
        if not ok:
            self._set_msg(self.msg_pw, err); return
        self.msg_pw.setText("")

        if pw != pw2:
            self._set_msg(self.msg_pw2, "비밀번호가 일치하지 않습니다."); return
        self.msg_pw2.setText("")

        if not name:
            lumi_dialog.warning(self, "오류", "이름을 입력하세요."); return
        if not phone or not phone.isdigit() or len(phone) != 11:
            lumi_dialog.warning(self, "오류", "휴대폰번호는 '-' 제외 11자리 숫자로 입력하세요."); return
        if not email or "." not in email.split("@")[-1]:
            lumi_dialog.warning(self, "오류", "올바른 이메일 주소를 입력하세요."); return
        if yr == "년도" or mo == "월" or dy == "일":
            lumi_dialog.warning(self, "오류", "생년월일을 선택하세요."); return

        # 이메일 인증 필수 확인
        if not self._email_verified or not self._signup_token:
            lumi_dialog.warning(self, "이메일 인증 필요",
                                "이메일 인증을 완료한 후 가입하세요.\n"
                                "'인증코드 발송' 버튼을 눌러 인증을 진행하세요.")
            return

        try:   # 비밀번호를 서버에 저장하기 전에 확인한다 — 저장 뒤에 날짜 오류로 실패하면 계정이 어중간하게 남는다
            bd = date(int(yr), int(mo), int(dy))
        except ValueError:
            lumi_dialog.warning(self, "오류", "없는 날짜예요. 생년월일을 다시 선택하세요."); return
        if bd > date.today():
            lumi_dialog.warning(self, "오류", "생년월일이 오늘보다 뒤예요. 다시 선택하세요."); return

        birthday = bd.isoformat()
        token = self._signup_token

        def work():
            if user_exists_by_username(uid) is True:   # 확인 못 하면(None) 서버 가입 단계가 중복을 막는다
                return "dup"
            return "ok" if finalize_signup(token, pw, uid, name, phone, birthday) else "fail"

        self.btn_signup.setEnabled(False)
        self.btn_signup.setText("가입하는 중...")
        self._run(work, self._on_signup_done)

    def _on_signup_done(self, result):
        self.btn_signup.setEnabled(True)
        self.btn_signup.setText("가입하기")
        if result == "dup":
            self._set_msg(self.msg_id, "이미 사용 중인 아이디입니다."); return
        if result != "ok":
            lumi_dialog.warning(self, "오류", "회원가입을 완료하지 못했습니다. 다시 시도해주세요.")
            return
        lumi_dialog.information(self, "가입 완료", "회원가입이 완료되었습니다!")
        self.clear_fields()
        self.signup_success.emit()

    def _val_pw(self, pw):
        if not (8 <= len(pw) <= 20): return False, "8~20자로 입력하세요."
        if not any(c.isalpha() for c in pw): return False, "영문·숫자·특수문자를 모두 포함해야 합니다."
        if not any(c.isdigit() for c in pw): return False, "영문·숫자·특수문자를 모두 포함해야 합니다."
        if not any(not c.isalnum() for c in pw): return False, "영문·숫자·특수문자를 모두 포함해야 합니다."
        return True, ""

    def clear_fields(self):
        self._gen += 1   # 아직 돌고 있는 요청의 결과는 화면에 반영하지 않는다
        self.btn_check.setEnabled(True)
        self.btn_signup.setEnabled(True)
        self.btn_signup.setText("가입하기")
        self._email_verified = False
        self._signup_token = None
        self._code_email = ""
        for w in [self.input_id, self.input_pw, self.input_pw2,
                  self.input_name, self.input_phone, self.input_email,
                  self.input_domain_custom, self.input_code]:
            w.clear()
        self.combo_domain.setCurrentIndex(0)
        self.combo_y.setCurrentIndex(0)
        self.combo_m.setCurrentIndex(0)
        self.combo_d.setCurrentIndex(0)
        for m in [self.msg_id, self.msg_pw, self.msg_pw2, self.msg_email, self.msg_code]:
            m.setText("")
        self.btn_send_code.setEnabled(EMAIL_AUTH_AVAILABLE)
        self.btn_send_code.setText("인증코드 발송")
        self.btn_verify_code.setEnabled(True)
        self.input_code.setEnabled(True)

    def update_theme(self, is_dark: bool):
        from widget.auth_style import overrides
        self.setStyleSheet("")   # 처음 표시 전에 남은 QSS 때문에 갱신이 안 되는 Qt 현상 방지
        self.setStyleSheet(get_stylesheet(is_dark) + overrides(is_dark))
