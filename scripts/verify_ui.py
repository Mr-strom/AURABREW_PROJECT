from streamlit.testing.v1 import AppTest
from pathlib import Path
app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=60).run()
assert not app.exception, [e.message for e in app.exception]
print("Initial UI loaded; buttons:",[b.label for b in app.button])
for key in ("clean","replacement","unknown","conflict"):
    app.radio[0].set_value(key)
    app.button(key="run_demo").click().run()
    assert not app.exception,[e.message for e in app.exception]
    result=app.session_state["result"]
    print("UI",key,result["status"],"revisions",result["revision_count"],"trace",len(result["trace"]))
    assert result["status"]==("answered" if key in ("clean","replacement") else "escalated")

