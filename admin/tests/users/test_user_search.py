from app.database.models import User
from app.extensions import db


def test_user_search_sorts_same_surname_by_name(flask_app, make_user):
    user_ids = [
        make_user("Sector Comedor"),
        make_user("Sector Comedor"),
        make_user("Sector Comedor"),
    ]
    with flask_app.app_context():
        names = ("Zoe", "Ana", "Mara")
        for user_id, name in zip(user_ids, names):
            db.session.get(User, user_id).nombre = name
        db.session.commit()

        ascending = User.search(
            {"nombre": "Sector Comedor"},
            sort="apellido",
            direction="asc",
            per_page=25,
        ).items
        descending = User.search(
            {"nombre": "Sector Comedor"},
            sort="apellido",
            direction="desc",
            per_page=25,
        ).items

        ascending_names = [user.nombre for user in ascending if user.id in user_ids]
        descending_names = [user.nombre for user in descending if user.id in user_ids]

    assert ascending_names == ["Ana", "Mara", "Zoe"]
    assert descending_names == ["Zoe", "Mara", "Ana"]
