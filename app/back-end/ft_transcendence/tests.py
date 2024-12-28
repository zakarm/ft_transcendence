"""Messages in the language of the player."""

import ast
import gettext
import re

from django.conf import settings
from django.test import TestCase

LOCALE = settings.BASE_DIR / "locale"
TRANSLATED = [code for code, _ in settings.LANGUAGES if code != "en"]


def read_catalog(language):
    """The messages of a .po file. Each one is on a line of its own, because makemessages runs with --no-wrap."""
    text = (LOCALE / language / "LC_MESSAGES" / "django.po").read_text()
    pairs = re.findall(r'^msgid (".+")\nmsgstr (".*")$', text, re.MULTILINE)
    return {ast.literal_eval(message): ast.literal_eval(words) for message, words in pairs}


def messages_in_code():
    for path in settings.BASE_DIR.rglob("*.py"):
        if {"venv", ".venv", "node_modules"} & set(path.parts):
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("gettext", "gettext_lazy"):
                yield ast.literal_eval(node.args[0])


class CatalogTests(TestCase):
    def test_every_message_is_translated(self):
        messages = set(messages_in_code())
        self.assertGreater(len(messages), 50)
        for language in TRANSLATED:
            catalog = read_catalog(language)
            self.assertEqual(messages - {message for message, words in catalog.items() if words}, set())
            self.assertEqual(set(catalog) - messages, set())

    def test_compiled_files_are_up_to_date(self):
        # The servers have no compiler for them, so they are in the repository
        for language in TRANSLATED:
            compiled = gettext.translation("django", LOCALE, [language])
            for message, words in read_catalog(language).items():
                self.assertEqual(compiled.gettext(message), words)


class LanguageTests(TestCase):
    def sign_in(self, **headers):
        body = {"email": "nobody@example.com", "password": "wrong password"}
        answer = self.client.post("/api/sign-in", body, content_type="application/json", headers=headers)
        self.assertEqual(answer.status_code, 401)
        return answer.json()["error"]

    def test_english_without_a_choice(self):
        self.assertEqual(self.sign_in(), ["Wrong email or password."])
        self.assertEqual(self.sign_in(accept_language="de"), ["Wrong email or password."])

    def test_language_of_the_browser(self):
        self.assertEqual(self.sign_in(accept_language="fr-FR,fr;q=0.9"), ["E-mail ou mot de passe incorrect."])

    def test_choice_comes_before_the_browser(self):
        self.client.cookies["language"] = "ar"
        self.assertEqual(
            self.sign_in(accept_language="fr"), ["البريد الإلكتروني أو كلمة المرور غير صحيحة."]
        )

    def test_messages_of_the_framework(self):
        self.client.cookies["language"] = "fr"
        answer = self.client.post("/api/sign-in", {}, content_type="application/json")
        self.assertEqual(answer.json()["email"], ["Ce champ est obligatoire."])
