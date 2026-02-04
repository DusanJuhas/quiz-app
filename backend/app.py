from flask import Flask, request, jsonify
from flask_cors import CORS
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from .db import Base, engine, get_session, dispose_session
from .models import Section, Question, Student, Attempt, AnswerKey
from .config import ADMIN_TOKEN

import csv
import io

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Vytvoř schéma, pokud neexistuje
Base.metadata.create_all(engine)

@app.teardown_appcontext
def remove_session(exception=None):
    dispose_session(exception)

def get_or_create_student(db, identifier: str) -> Student:
    identifier = (identifier or "").strip()
    if not identifier:
        raise ValueError("Chybí identifikátor studenta (např. jméno nebo e-mail).")
    stu = db.query(Student).filter(Student.identifier == identifier).first()
    if stu:
        return stu
    stu = Student(identifier=identifier)
    db.add(stu)
    db.commit()
    db.refresh(stu)
    return stu

# ---- API ----

@app.get("/api/sections")
def list_sections():
    db = get_session()
    sections = db.query(Section).order_by(Section.order_index.asc(), Section.id.asc()).all()
    out = [{"id": s.id, "name": s.name, "order_index": s.order_index} for s in sections]
    return jsonify(out)

@app.get("/api/sections/<int:section_id>/question")
def get_random_question(section_id: int):
    db = get_session()
    q = (db.query(Question)
           .filter(Question.section_id == section_id)
           .order_by(func.random())
           .first())
    if not q:
        return jsonify({"detail": "V této sekci nejsou žádné otázky."}), 404

    choices = [
        {"key": "A", "text": q.option_a},
        {"key": "B", "text": q.option_b},
        {"key": "C", "text": q.option_c},
        {"key": "D", "text": q.option_d},
    ]
    # (Volitelně) zamíchat zobrazení: import random; random.shuffle(choices)

    return jsonify({
        "id": q.id,
        "section_id": q.section_id,
        "question_text": q.question_text,
        "choices": choices
    })

@app.post("/api/questions/<int:question_id>/answer")
def check_answer(question_id: int):
    db = get_session()
    payload = request.get_json(silent=True) or {}
    selected = (payload.get("selected") or "").strip().upper()
    student_identifier = (payload.get("student") or "").strip()

    if selected not in {"A", "B", "C", "D"}:
        return jsonify({"detail": "Neplatná volba – očekává se A/B/C/D."}), 400

    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        return jsonify({"detail": "Otázka nenalezena."}), 404

    try:
        stu = get_or_create_student(db, student_identifier)
    except ValueError as e:
        return jsonify({"detail": str(e)}), 400

    correct = (selected == (q.correct_option.value if hasattr(q.correct_option, "value") else q.correct_option))
    attempt = Attempt(
        student_id=stu.id,
        question_id=q.id,
        selected=AnswerKey(selected),
        correct=bool(correct)
    )
    db.add(attempt)
    db.commit()

    correct_opt = q.correct_option.value if hasattr(q.correct_option, "value") else q.correct_option
    return jsonify({
        "correct": bool(correct),
        "correct_option": correct_opt,
        "explanation": q.explanation
    })

# Jednoduchý výpis pokusů daného studenta (pomůže při kontrole)
@app.get("/api/students/<string:identifier>/attempts")
def student_attempts(identifier: str):
    db = get_session()
    stu = db.query(Student).filter(Student.identifier == identifier).first()
    if not stu:
        return jsonify({"detail": "Student nenalezen."}), 404
    attempts = (db.query(Attempt, Question, Section)
                  .join(Question, Attempt.question_id == Question.id)
                  .join(Section, Question.section_id == Section.id)
                  .filter(Attempt.student_id == stu.id)
                  .order_by(Attempt.created_at.desc())
                  .limit(100)
                  .all())
    out = []
    for at, q, sec in attempts:
        out.append({
            "created_at": at.created_at.isoformat(),
            "section": sec.name,
            "question": q.question_text,
            "selected": at.selected.value if hasattr(at.selected, "value") else at.selected,
            "correct": at.correct,
            "correct_option": q.correct_option.value if hasattr(q.correct_option, "value") else q.correct_option
        })
    return jsonify(out)

# ---- CSV import ----
# Očekávané sloupce CSV:
# section_name, section_order, question_text, option_a, option_b, option_c, option_d, correct_option, explanation
@app.post("/api/import")
def import_csv():
    token = request.headers.get("X-Admin-Token")
    if token != ADMIN_TOKEN:
        return jsonify({"detail": "Neautorizováno."}), 401

    if "file" not in request.files:
        return jsonify({"detail": "Chybí CSV soubor (pole 'file')."}), 400

    file_storage = request.files["file"]
    try:
        text = file_storage.read().decode("utf-8")
    except Exception:
        return jsonify({"detail": "Nepodařilo se načíst CSV v kódování UTF-8."}), 400

    db = get_session()
    reader = csv.DictReader(io.StringIO(text))
    required = {"section_name", "section_order", "question_text", "option_a", "option_b",
                "option_c", "option_d", "correct_option", "explanation"}
    if set(reader.fieldnames or []) != required and not required.issubset(set(reader.fieldnames or [])):
        return jsonify({"detail": f"CSV musí obsahovat sloupce: {', '.join(sorted(required))}"}), 400

    created_sections = 0
    created_questions = 0
    for i, row in enumerate(reader, start=2):  # start=2 kvůli hlavičce
        name = (row.get("section_name") or "").strip()
        if not name:
            return jsonify({"detail": f"Řádek {i}: chybí section_name"}), 400
        try:
            order_idx = int((row.get("section_order") or "0").strip())
        except ValueError:
            return jsonify({"detail": f"Řádek {i}: section_order musí být číslo"}), 400

        sec = db.query(Section).filter(Section.name == name).first()
        if not sec:
            sec = Section(name=name, order_index=order_idx)
            db.add(sec)
            db.flush()  # zatím bez commit, ať máme sec.id
            created_sections += 1

        qtext = (row.get("question_text") or "").strip()
        oa = (row.get("option_a") or "").strip()
        ob = (row.get("option_b") or "").strip()
        oc = (row.get("option_c") or "").strip()
        od = (row.get("option_d") or "").strip()
        correct = (row.get("correct_option") or "").strip().upper()
        expl = (row.get("explanation") or "").strip()

        if correct not in {"A", "B", "C", "D"}:
            return jsonify({"detail": f"Řádek {i}: correct_option musí být A/B/C/D"}), 400
        if not all([qtext, oa, ob, oc, od, expl]):
            return jsonify({"detail": f"Řádek {i}: prázdná pole nejsou povolena"}), 400

        q = Question(
            section_id=sec.id,
            question_text=qtext,
            option_a=oa, option_b=ob, option_c=oc, option_d=od,
            correct_option=AnswerKey(correct),
            explanation=expl
        )
        db.add(q)
        try:
            db.flush()
            created_questions += 1
        except IntegrityError:
            db.rollback()
            return jsonify({"detail": f"Řádek {i}: otázka v této sekci už existuje (duplicitní text)."}), 400

    db.commit()
    return jsonify({
        "status": "ok",
        "created_sections": created_sections,
        "created_questions": created_questions
    })
