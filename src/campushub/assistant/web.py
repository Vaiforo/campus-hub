"""Веб-интерфейс проверки ответов по материалам CampusHub."""

import json
import os

import streamlit as st

from campushub.assistant import QUESTIONS, RESULTS, retrieve

st.set_page_config(page_title="CampusHub · Проверка ответов", layout="wide")
st.title("Проверка ответов CampusHub")
st.caption("Поиск BM25 · GigaChat · Ragas")


def show_chunks(chunks):
    if not chunks:
        st.info("Совпадений нет.")
    for chunk in chunks:
        st.markdown(f"[{chunk['title']}]({chunk['url']})")
        st.text(chunk["text"])


def scores(row):
    return {
        "Context Recall": row["context_recall"],
        "Faithfulness": row["faithfulness"],
        "Судья (0–2)": row["judge"]["score"] if row["judge"] else None,
    }


def show_row(row):
    st.write("**Вопрос**", row["question"])
    st.write("**Эталон**", row["reference"])
    st.write("**Ответ**", row["answer"] or "—")
    for col, (name, value) in zip(st.columns(3), scores(row).items()):
        col.metric(name, round(value, 3) if value is not None else "—")
    if row["judge"]:
        st.write("**Обоснование**", row["judge"]["explanation"])
    for stage, message in row["errors"].items():
        st.error(f"{stage} · {message}")
    show_chunks(row["chunks"])


def show_report(report):
    rows = report["rows"]
    st.subheader(f"Результаты · top_k = {report['top_k']}")
    st.caption(report["started"])
    if len(rows) > 1:
        st.dataframe([{"ID": row["id"], "Вопрос": row["question"], **scores(row),
                       "Ошибок": len(row["errors"])} for row in rows], hide_index=True)
        selected = st.selectbox("Открыть результат", rows, format_func=lambda r: r["question"])
    else:
        selected = rows[0]
    show_row(selected)


mode = st.radio("Режим", ["Из набора", "Свой вопрос", "Все 10", "Сравнение"], horizontal=True)
if mode == "Сравнение":
    selected = st.selectbox("Вопрос", QUESTIONS, format_func=lambda q: q["question"])
    for col, k in zip(st.columns(2), (1, 3)):
        with col:
            st.subheader(f"top_k = {k}")
            path = RESULTS / f"top-{k}.json"
            if path.exists():
                report = json.loads(path.read_text(encoding="utf-8"))
                show_row(next(r for r in report["rows"] if r["id"] == selected["id"]))
            else:
                st.info("Полный прогон ещё не сохранён. Ниже только результаты поиска.")
                show_chunks(retrieve(selected["question"], k))
    st.stop()

k = st.radio("top_k", [1, 3], horizontal=True)
if mode == "Из набора":
    cases = [st.selectbox("Вопрос", QUESTIONS, format_func=lambda q: q["question"])]
elif mode == "Свой вопрос":
    cases = [{"id": "custom", "question": st.text_input("Вопрос").strip(),
              "reference": st.text_area("Эталон").strip()}]
else:
    cases = QUESTIONS

if len(cases) == 1 and cases[0]["question"]:
    with st.expander("Предпросмотр поиска"):
        show_chunks(retrieve(cases[0]["question"], k))

key = (mode, k, cases[0]["question"], cases[0]["reference"])
if st.button("Запустить проверку", type="primary"):
    st.session_state.pop("last", None)
    if not cases[0]["question"] or not cases[0]["reference"]:
        st.error("Введите вопрос и эталон.")
    elif not os.getenv("GIGACHAT_CREDENTIALS"):
        st.error("Задайте GIGACHAT_CREDENTIALS и перезапустите Streamlit.")
    else:
        from campushub.assistant.evaluation import run

        bar = st.progress(0)
        try:
            report = run(cases, k, lambda i, n: bar.progress(i / n))
            st.session_state.last = (key, report)
        except RuntimeError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"{type(exc).__name__} · Не удалось завершить проверку.")
        finally:
            bar.empty()

last = st.session_state.get("last")
report = last[1] if last and last[0] == key else None
if report is None and mode == "Все 10":
    paths = [RESULTS / f"top-{k}{suffix}.json" for suffix in ("", "-partial")]
    path = max((p for p in paths if p.exists()), key=lambda p: p.stat().st_mtime, default=None)
    if path:
        report = json.loads(path.read_text(encoding="utf-8"))

if report:
    if any(row["answer"] and row["judge"] is None for row in report["rows"]):
        if st.button("Повторить только пропущенные оценки судьи"):
            from campushub.assistant.evaluation import retry_judges

            try:
                retry_judges(report)
                st.session_state.last = (key, report)
                st.rerun()
            except RuntimeError as exc:
                st.error(str(exc))
    show_report(report)
