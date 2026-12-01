from io import BytesIO
from uuid import uuid4

import httpx
import streamlit as st
import streamlit.components.v1 as components

import avatar
import ingest
import interview
import questions
import scorecard
import store

st.set_page_config(page_title="AI Interviewer")
st.title("AI Interviewer")


@st.cache_resource
def ensure_jd_indexed() -> int:
    return store.index_jds()


ensure_jd_indexed()

defaults = {
    "page": "Start",
    "start_stage": "name",
    "chat_history": [{"role": "assistant", "content": "Hi! Say your name."}],
    "name": "",
    "role": "",
    "interview_mode": "Video (avatar)",
    "active_mode": "Video (avatar)",
    "jd_text": "",
    "resume_text": "",
    "questions": [],
    "question_index": 0,
    "session_id": "",
    "agent_id": "",
    "transcript": [],
    "scorecard": None,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

if st.session_state["page"] == "Start":
    st.header("Start")
    selected_mode = st.radio(
        "Interview mode",
        ["Video (avatar)", "Text"],
        horizontal=True,
        key="interview_mode",
    )
    video_minutes = None
    if selected_mode == "Video (avatar)":
        try:
            video_minutes = avatar.minutes_left()
        except (httpx.HTTPError, ValueError):
            pass
        if video_minutes is not None:
            st.caption(
                f"Free interview minutes left this month: {video_minutes:.1f}"
            )
            if video_minutes < 2:
                st.warning(
                    "Not enough free minutes for a video interview this month; "
                    "switch to Text mode or wait for the reset."
                )

    for message in st.session_state["chat_history"]:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    if st.session_state["start_stage"] in ("name", "role"):
        placeholder = (
            "Say your name."
            if st.session_state["start_stage"] == "name"
            else "What role are you applying for?"
        )
        user_message = st.chat_input(placeholder)
        if user_message and user_message.strip():
            user_message = user_message.strip()
            st.session_state["chat_history"].append(
                {"role": "user", "content": user_message}
            )
            if st.session_state["start_stage"] == "name":
                st.session_state["name"] = user_message
                assistant_message = (
                    f"Nice to meet you, {user_message}. "
                    "What role are you applying for?"
                )
                st.session_state["start_stage"] = "role"
            else:
                st.session_state["role"] = user_message
                assistant_message = "Great. Upload your resume (PDF) below."
                st.session_state["start_stage"] = "resume"
            st.session_state["chat_history"].append(
                {"role": "assistant", "content": assistant_message}
            )
            st.rerun()

    if st.session_state["start_stage"] == "resume":
        resume_file = st.file_uploader("Upload your resume (PDF)", type=["pdf"])
        if resume_file is not None:
            with st.spinner("Preparing your interview..."):
                resume_text = ingest.read_resume(BytesIO(resume_file.getvalue()))
                retrieved_chunks = store.search(st.session_state["role"], k=4)

                if not retrieved_chunks:
                    st.error("No job description chunks found. Please index the JDs first.")
                else:
                    active_mode = selected_mode
                    if video_minutes is not None and video_minutes < 2:
                        active_mode = "Text"
                    jd_text = "\n\n".join(
                        f"Source: {item['source']}\n{item['chunk']}"
                        for item in retrieved_chunks
                    )
                    question_count = (
                        3
                        if active_mode == "Video (avatar)"
                        else 5
                    )
                    generated_questions = questions.generate_questions(
                        jd_text, resume_text, n=question_count
                    )
                    agent_id = ""
                    if active_mode == "Video (avatar)":
                        agent_id = avatar.create_interviewer(
                            st.session_state["name"],
                            st.session_state["role"],
                            [item["question"] for item in generated_questions],
                        )

                    st.session_state["jd_text"] = jd_text
                    st.session_state["resume_text"] = resume_text
                    st.session_state["questions"] = generated_questions
                    st.session_state["question_index"] = 0
                    st.session_state["session_id"] = str(uuid4())
                    st.session_state["agent_id"] = agent_id
                    st.session_state["active_mode"] = active_mode
                    st.session_state["transcript"] = []
                    st.session_state["scorecard"] = None
                    st.session_state["page"] = "Interview"
                    st.rerun()

elif st.session_state["page"] == "Interview":
    generated_questions = st.session_state["questions"]
    if st.session_state["active_mode"] == "Video (avatar)":
        st.header(
            f"Interview for {st.session_state['role']}: {st.session_state['name']}"
        )
        st.info(
            "Click Start Conversation below and allow camera and microphone access. "
            "The interview lasts about 90 seconds."
        )
        components.iframe(avatar.call_url(st.session_state["agent_id"]), height=620)

        if st.button("I finished the interview"):
            call = avatar.latest_call(st.session_state["agent_id"])
            status = call.get("status") if call else None
            if (
                not call
                or not isinstance(status, dict)
                or status.get("type") != "completed"
            ):
                st.warning(
                    "The call has not ended yet, wait a few seconds and click again"
                )
            else:
                call_id = call.get("id")
                if not call_id:
                    st.error("The completed call response did not include a call ID.")
                else:
                    messages = avatar.transcript(call_id)
                    question_answers = avatar.pairs(messages)
                    if not question_answers:
                        st.warning(
                            "No question-and-answer pairs were found in the transcript."
                        )
                    else:
                        with st.spinner("Evaluating your interview answers..."):
                            for question, answer in question_answers:
                                interview.evaluate_and_save(
                                    st.session_state["session_id"], question, answer
                                )
                        st.session_state["transcript"] = messages
                        st.session_state["page"] = "Scorecard"
                        st.rerun()
    else:
        question_index = st.session_state["question_index"]
        total_questions = len(generated_questions)

        if question_index >= total_questions:
            st.session_state["page"] = "Scorecard"
            st.rerun()

        current_question = generated_questions[question_index]
        st.header(f"Interview for {st.session_state['role']}: {st.session_state['name']}")
        st.write(f"Question {question_index + 1} of {total_questions}")
        st.write(current_question["question"])
        st.caption(f"Skill: {current_question['skill']}")

        with st.form(f"answer_form_{question_index}"):
            candidate_answer = st.text_area("Your answer")
            submitted = st.form_submit_button("Submit")

        if submitted:
            if not candidate_answer.strip():
                st.error("Please enter an answer before submitting.")
            else:
                with st.spinner("Evaluating your answer..."):
                    interview.evaluate_and_save(
                        st.session_state["session_id"],
                        current_question["question"],
                        candidate_answer,
                    )
                st.session_state["question_index"] += 1
                if st.session_state["question_index"] >= total_questions:
                    st.session_state["page"] = "Scorecard"
                st.rerun()

elif st.session_state["page"] == "Scorecard":
    st.header("Scorecard")
    if st.session_state["scorecard"] is None:
        with st.spinner("Building your scorecard..."):
            st.session_state["scorecard"] = scorecard.build_scorecard(
                st.session_state["session_id"],
                st.session_state["jd_text"],
                st.session_state["resume_text"],
            )

    result = st.session_state["scorecard"]
    score_column, match_column = st.columns(2)
    score_column.metric("Interview score", f"{result['interview_score']:.1f} / 100")
    match_column.metric("Job match", f"{result['match_percent']}%")

    st.subheader("Missing skills")
    for skill in result["missing_skills"]:
        st.markdown(f"- {skill}")

    st.info(result["project_line"])
    st.subheader("Answer feedback")
    st.dataframe(
        [
            {"question": row["question"], "score": row["score"], "gaps": row["gaps"]}
            for row in result["per_question"]
        ],
        hide_index=True,
        width="stretch",
    )

    if (
        st.session_state["active_mode"] == "Video (avatar)"
        and st.session_state["transcript"]
    ):
        with st.expander("Transcript"):
            for message in st.session_state["transcript"]:
                role = "assistant" if message["sender"] == "ai" else "user"
                with st.chat_message(role):
                    st.write(message["message"])
