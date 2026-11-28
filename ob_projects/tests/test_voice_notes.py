import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.cards import get_task_cards
from ob_projects.api.tasks import quick_add_task


class TestVoiceNotes(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.project = frappe.get_doc(
			doctype="Project", project_name=f"Voice Project {frappe.generate_hash(length=6)}"
		).insert().name

	def _attach(self, task, file_name):
		frappe.get_doc(
			doctype="File",
			file_name=file_name,
			attached_to_doctype="Task",
			attached_to_name=task,
			is_private=1,
			content=b"not really audio",
		).insert(ignore_permissions=True)

	def test_a_task_card_counts_its_voice_notes_apart_from_other_files(self):
		task = quick_add_task("Explained out loud", self.project)["name"]
		self._attach(task, "voice-note-2026-11-28-1030.webm")
		self._attach(task, "voice-note-2026-11-28-1045.m4a")
		self._attach(task, "invoice-sample.pdf")

		[card] = get_task_cards({"name": task})

		self.assertEqual((card.voice_note_count, card.attachment_count), (2, 3))

	def test_a_task_without_voice_notes_counts_none(self):
		task = quick_add_task("Written down", self.project)["name"]
		self._attach(task, "brief.pdf")

		[card] = get_task_cards({"name": task})

		self.assertEqual(card.voice_note_count, 0)
