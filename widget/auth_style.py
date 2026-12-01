"""회원가입 / 아이디 찾기 / 비밀번호 찾기 화면을 로그인 화면(widget/login_widget.py)과
같은 분위기로 맞추는 공통 덮어쓰기 스타일.

각 화면이 가진 기존 스타일시트 뒤에 붙여서 쓴다 — 같은 선택자는 뒤에 오는 쪽이
이기므로, 화면별 고유 스타일(결과 박스, 단계 표시 등)은 그대로 두고 카드/입력칸/
버튼 모양만 통일된다.
"""

from settings.theme import glass_enabled

CARD_WIDTH = 390


def run_in_background(owner, fn, on_done):
    """서버 요청 fn()을 화면 밖 스레드에서 돌리고, 끝나면 화면 스레드에서 on_done(결과)를 부른다.
    기다리는 동안 화면이 굳지 않게 하려고 쓴다. fn이 예외를 던지면 결과로 그 예외 객체가 온다.

    owner(화면 위젯)에 _gen 값이 있으면, 요청을 보낸 뒤 그 값이 바뀐 경우(입력 초기화 등)
    결과를 버린다 — 지운 화면에 늦게 온 결과가 뜨지 않게."""
    from PyQt6.QtCore import QThread, pyqtSignal

    class _Task(QThread):
        done = pyqtSignal(object)

        def run(self):
            # 스레드 안에서 예외가 새어 나가면 PyQt가 앱 전체를 강제 종료하므로 여기서 잡는다
            try:
                result = fn()
            except Exception as e:
                result = e
            self.done.emit(result)

    gen = getattr(owner, "_gen", 0)
    task = _Task()
    tasks = owner.__dict__.setdefault("_bg_tasks", set())   # 끝나기 전에 사라지지 않게 잡아 둔다
    tasks.add(task)

    def finished(result):
        tasks.discard(task)
        task.deleteLater()
        if getattr(owner, "_gen", 0) == gen:
            on_done(result)
    task.done.connect(finished)
    task.start()


def add_eye_toggle(line_edit):
    """비밀번호 입력칸 오른쪽 안에 "보기/숨김" 버튼을 붙인다 (로그인 화면과 같은 모양)."""
    from PyQt6.QtWidgets import QHBoxLayout, QPushButton
    from PyQt6.QtCore import Qt
    btn = QPushButton("보기"); btn.setObjectName("Eye")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setCheckable(True)
    btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def toggle(on):
        from PyQt6.QtWidgets import QLineEdit
        line_edit.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password)
        btn.setText("숨김" if on else "보기")

    btn.toggled.connect(toggle)
    lay = QHBoxLayout(line_edit)
    lay.setContentsMargins(0, 0, 8, 0); lay.addStretch(); lay.addWidget(btn)
    return btn

# 확인창/입력창/팝업용 스타일. Windows가 다크 모드면 팝업 배경이 검정이 되는데, 글씨 색은
# 화면 쪽 스타일(QLabel 규칙)을 상속받아 어두워서 안 보인다 — 배경/글씨/버튼을 직접 지정해
# OS 설정과 무관하게 항상 읽히게 한다. 이 팝업을 만드는 화면의 스타일시트마다 붙여 쓴다.
DIALOG_QSS = """
    QMessageBox, QInputDialog, QDialog { background-color: #FFFFFF; }
    QMessageBox QLabel, QInputDialog QLabel, QDialog QLabel {
        color: #222222; background: transparent; border: none; font-size: 13px; }
    QMessageBox QPushButton, QInputDialog QPushButton, QDialog QPushButton {
        background-color: #F3F4F6; color: #111111; border: 1px solid #C9CCD3;
        border-radius: 6px; padding: 5px 16px; min-width: 64px; }
    QMessageBox QPushButton:hover, QInputDialog QPushButton:hover,
    QDialog QPushButton:hover { background-color: #E5E7EB; }
    QDialog QScrollArea, QDialog QScrollArea > QWidget > QWidget { background-color: #FFFFFF; border: none; }
    QInputDialog QLineEdit { background-color: #FFFFFF; color: #111111; border: 1px solid #C9CCD3;
        border-radius: 6px; padding: 4px 8px; min-height: 24px; }
"""


def colors(is_dark: bool) -> dict:
    """로그인·회원가입·찾기 화면 공통 색. 투명 모드면 카드·입력칸이 앱 뒤의 빛을 비친다."""
    if is_dark:
        c = dict(bg="#1B1736", card="#272148", text="#EEF0F6", sub="#9AA0B4", inp="#2F2959", inp_focus="#272148", brd="#3E3770",
                 acc="#B7A6FF", acc2="#8B78EE", hv="#C6B9FF", btx="#1A1731", b2hv="#352E63", b2="#272148")
        if glass_enabled():
            c.update(bg="transparent", card="rgba(255, 255, 255, 26)", sub="#B4B8CC", inp="rgba(12, 9, 34, 110)", inp_focus="rgba(12, 9, 34, 150)",
                     brd="#5A5196", b2="rgba(255, 255, 255, 22)", b2hv="rgba(255, 255, 255, 44)")
    else:
        c = dict(bg="#F3EEFF", card="#FFFFFF", text="#221D40", sub="#6B7280", inp="#F6F4FD", inp_focus="#FFFFFF", brd="#E3DEF5",
                 acc="#8B78EE", acc2="#A793FF", hv="#7A66E0", btx="#FFFFFF", b2hv="#F1EDFF", b2="#FFFFFF")
        if glass_enabled():
            # 반투명 테두리는 뒤 빛과 섞여 끊겨 보여 불투명하게 둔다
            c.update(bg="transparent", card="rgba(255, 255, 255, 120)", sub="#544F73", inp="rgba(255, 255, 255, 150)", inp_focus="rgba(255, 255, 255, 215)",
                     brd="#C4B9F0", acc="#7A66E0", hv="#6A56D0", b2="rgba(255, 255, 255, 130)", b2hv="rgba(255, 255, 255, 200)")
    return c


def overrides(is_dark: bool) -> str:
    c = colors(is_dark)
    bg, card, text, sub, inp, brd, acc, acc2, hv, btx = (c[k] for k in ("bg", "card", "text", "sub", "inp", "brd", "acc", "acc2", "hv", "btx"))
    inp_focus = c["inp_focus"]
    return f"""
        QFrame#Root {{ background-color: {bg}; }}
        QScrollArea {{ background: transparent; border: none; }}
        QWidget#AuthPage {{ background: transparent; }}
        QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 2px; }}
        QScrollBar::handle:vertical {{ background: {brd}; border-radius: 3px; min-height: 30px; }}
        QScrollBar::handle:vertical:hover {{ background: {acc}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; width: 0px; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
        QFrame#Card {{ background-color: {card}; border-radius: 24px; border: 1px solid {brd}; }}
        QLabel#H1  {{ font-size: 20px; font-weight: 800; color: {text}; }}
        QLabel#Sub {{ font-size: 12px; color: {sub}; }}
        QLabel#Lbl {{ font-size: 11px; font-weight: 700; color: {sub}; letter-spacing: 0px; }}
        QLabel#Err {{ font-weight: 600; }}
        QLineEdit {{
            background-color: {inp}; color: {text};
            border: 1.5px solid {brd}; border-radius: 14px;
            padding: 0 14px; font-size: 13px; min-height: 40px;
        }}
        QLineEdit:focus {{ border: 1.5px solid {acc}; background-color: {inp_focus}; }}
        QPushButton#P {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {acc2}, stop:1 {acc});
            color: {btx}; border: none; border-radius: 14px;
            font-size: 14px; font-weight: 800; min-height: 44px;
        }}
        QPushButton#P:hover {{ background-color: {hv}; }}
        QPushButton#P:disabled {{ background-color: {brd}; color: {sub}; }}
        QPushButton#BtnCheck, QPushButton#S {{
            border-radius: 12px; font-weight: 700;
        }}
        QPushButton#L {{ color: {acc}; font-weight: 700; }}
        QPushButton#L:hover {{ color: {hv}; }}
        QComboBox {{ border-radius: 14px; min-height: 40px; }}
        QPushButton#Eye {{
            background: transparent; border: none; color: {sub};
            font-size: 11px; font-weight: 700; padding: 0 4px; min-height: 20px; }}
        QPushButton#Eye:hover {{ color: {acc}; }}
    """ + DIALOG_QSS
