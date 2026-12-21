import unittest

from inboxbot.text import detect_language, find_ticket_refs, mask_personal_data


class TicketRefsTest(unittest.TestCase):
    def test_normalises_the_ways_customers_write_ticket_numbers(self):
        for text in ("SR-40133", "sr 40133 kab hoga", "Ticket SR40133.", "sr - 40133"):
            with self.subTest(text=text):
                self.assertEqual(find_ticket_refs(text).valid, ("SR-40133",))

    def test_wrong_length_number_is_never_guessed_as_a_real_ticket(self):
        refs = find_ticket_refs("SR-4011 status please")
        self.assertEqual(refs.valid, ())
        self.assertEqual(refs.invalid, ("SR-4011",))


class MaskingTest(unittest.TestCase):
    def test_removes_aadhaar_and_phone_numbers(self):
        masked = mask_personal_data("Aadhaar no 4521 8890 1234. Call me on +91 90000 11223. SR-40141.")
        self.assertNotIn("4521", masked.text)
        self.assertNotIn("90000", masked.text)
        self.assertIn("SR-40141", masked.text)
        self.assertEqual(masked.found, {"government_id", "phone"})


class LanguageTest(unittest.TestCase):
    def test_detects_hinglish(self):
        self.assertEqual(detect_language("technician kab aayega? Kal se wait kar rahe hain"), "hinglish")
        self.assertEqual(detect_language("Could you share the status of SR-40087?"), "english")


if __name__ == "__main__":
    unittest.main()
