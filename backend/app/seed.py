import os
from argparse import ArgumentParser
from datetime import date, timedelta

import bcrypt
from sqlalchemy import select

from .database import SessionLocal
from .models import Project, ProjectRequest, User


def seed(local_demo: bool = False) -> None:
    password = b"demo" if local_demo else os.environ["DEMO_PASSWORD"].encode()
    if not local_demo and not 12 <= len(password) <= 72:
        raise ValueError("DEMO_PASSWORD must be between 12 and 72 bytes")

    accounts = [
        ("head", "Department Head", "head"),
        ("pc", "Project Coordinator", "pc"),
        ("member", "BIM Team Member", "tm"),
        ("reviewer", "BIM Reviewer", "tm"),
        ("management", "Management", "management"),
    ]
    with SessionLocal.begin() as db:
        users = {}
        for login, name, role in accounts:
            original_email = f"{login}@spbms.example"
            email = f"{login}@demo.test" if local_demo else original_email
            user = db.scalar(select(User).where(User.email == email))
            if user is None and local_demo:
                user = db.scalar(select(User).where(User.email == original_email))
                if user is not None:
                    user.email = email
                    user.password_hash = bcrypt.hashpw(password, bcrypt.gensalt()).decode()
            if user is None:
                user = User(email=email, name=name, role=role, password_hash=bcrypt.hashpw(password, bcrypt.gensalt()).decode())
                db.add(user)
            users[login] = user
        db.flush()
        if not db.scalar(select(Project.id).where(Project.name == "Harbour Tower BIM")):
            today = date.today()
            db.add(Project(
                name="Harbour Tower BIM",
                contract_hours=120,
                starts=today - timedelta(days=7),
                ends=today + timedelta(days=90),
                head_id=users["head"].id,
                pc_id=users["pc"].id,
            ))
        if local_demo:
            today = date.today()
            samples = [
                ("Marina Office Campus", 240, -30, 60, False),
                ("Creekside Residential", 180, -120, -10, True),
                ("Central Transit Hub", 320, -150, -25, True),
            ]
            for name, hours, start_offset, end_offset, completed in samples:
                if db.scalar(select(Project.id).where(Project.name == name)) is not None:
                    continue
                project = Project(
                    name=name, contract_hours=hours, approved_hours=hours if completed else None,
                    starts=today + timedelta(days=start_offset), ends=today + timedelta(days=end_offset),
                    head_id=users["head"].id, pc_id=users["pc"].id,
                )
                db.add(project)
                if completed:
                    db.flush()
                    db.add(ProjectRequest(
                        project_id=project.id, user_id=users["pc"].id, kind="closure", status="approved",
                        reason="Completed sample project", reviewed_on=project.ends, reviewer_id=users["head"].id,
                        submitted_on=project.ends,
                    ))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--local-demo", action="store_true", help="Use simple accounts for a loopback-only demo.")
    seed(local_demo=parser.parse_args().local_demo)
