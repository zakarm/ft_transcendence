from django.db import migrations


def delete_matches(apps, schema_editor):
    """Light trails gave no experience, levels or badges, so nothing else depends on its matches."""
    apps.get_model("game", "Match").objects.filter(game="trails").delete()


class Migration(migrations.Migration):
    """Air hockey replaced light trails, whose app and records are gone for good."""

    dependencies = [
        ("game", "0005_arenas_and_characters"),
        # Its rows about a match are deleted together with the match.
        ("stats", "0001_initial"),
    ]

    operations = [
        # The app had this table. A database made after its removal never had it.
        migrations.RunSQL('DROP TABLE IF EXISTS "TrailsRatings"', migrations.RunSQL.noop),
        migrations.RunSQL(
            "DELETE FROM django_migrations WHERE app = 'trails'", migrations.RunSQL.noop
        ),
        migrations.RunPython(delete_matches, migrations.RunPython.noop),
    ]
