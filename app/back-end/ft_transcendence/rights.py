"""What the database users of the services may do. See services.py for who owns what."""

from django.apps import apps
from django.db import connection, transaction

from .services import PRIVATE_TABLES, SERVICES, SHARED_TABLES, get_database_user

WRITE = "SELECT, INSERT, UPDATE, DELETE"


def get_owned_models(service):
    return [
        model
        for app in service.apps
        for model in apps.get_app_config(app.rpartition(".")[2]).get_models(
            include_auto_created=True
        )
    ]


def set_rights(passwords, get_user=get_database_user):
    """`passwords` has one for each service."""
    with transaction.atomic(), connection.cursor() as cursor:
        for name, service in SERVICES.items():
            user = connection.ops.quote_name(get_user(name))
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [get_user(name)])
            if not cursor.fetchone():
                cursor.execute(f"CREATE ROLE {user}")
            cursor.execute(f"ALTER ROLE {user} LOGIN PASSWORD %s", [passwords[name]])
            for command in list_grants(name, service):
                cursor.execute(command.format(user=user))


def list_grants(name, service):
    yield "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {user}"
    yield "REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {user}"
    yield "GRANT SELECT ON ALL TABLES IN SCHEMA public TO {user}"
    if name != "accounts":
        for label in PRIVATE_TABLES:
            yield f"REVOKE SELECT ON {get_table(apps.get_model(label))} FROM {{user}}"

    for model in [*get_owned_models(service), *map(apps.get_model, SHARED_TABLES)]:
        yield f"GRANT {WRITE} ON {get_table(model)} TO {{user}}"
        for sequence in find_sequences(model):
            yield f"GRANT USAGE ON SEQUENCE {sequence} TO {{user}}"
    for label, fields in service.changes.items():
        model = apps.get_model(label)
        columns = ", ".join(quote(model._meta.get_field(field).column) for field in fields)
        yield f"GRANT UPDATE ({columns}) ON {get_table(model)} TO {{user}}"
    for label in service.deletes:
        yield f"GRANT DELETE ON {get_table(apps.get_model(label))} TO {{user}}"


def quote(name):
    return connection.ops.quote_name(name)


def get_table(model):
    return quote(model._meta.db_table)


def find_sequences(model):
    """The counters behind its numbers. PostgreSQL only checks the rights of older kinds."""
    with connection.cursor() as cursor:
        for field in model._meta.local_concrete_fields:
            cursor.execute(
                "SELECT pg_get_serial_sequence(%s, %s)", [get_table(model), field.column]
            )
            if sequence := cursor.fetchone()[0]:
                yield sequence
