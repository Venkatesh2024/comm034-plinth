import unittest
from pathlib import Path
from reading import (STOP, inspect_label, sentences, word_frequency,
                     sentence_lengths, sentence_starts)


class Measures(unittest.TestCase):
    def test_limits(self):
        text = " ".join(f"entry{n:02}." for n in reversed(range(90)))
        row = inspect_label(text.encode())
        self.assertEqual(row["terms"][-1], dict(term="entry49", count=1))
        self.assertEqual(row["openings"][-1]["term"], "entry29")

    def test_common(self):
        self.assertEqual(len(STOP), 127)
        result = inspect_label((" ".join(STOP) + ". The. The.").encode())
        self.assertFalse(result["terms"])
        self.assertEqual(result["openings"][0], dict(term="the", count=2))

    def test_museum_numbers(self):
        sample = "Fig. 6: No. 456-B is 2.5 cm wide! A potter’s mark…"
        self.assertEqual(list(sentences(sample)), [
            ["fig","6","no","456-b","is","2.5","cm","wide"],["a","potter's","mark"]])

    def test_unicode(self):
        row = inspect_label("Cafe\u0301. CAFÉ!".encode("utf-8-sig"))
        self.assertEqual(row["terms"], [{"term": "café", "count": 2}])

    def test_statistics(self):
        data = inspect_label(b"Stop! Look once? Now try again. Read\nthis aloud please")
        stats = data["lengths"]
        self.assertEqual((stats["mean"],stats["median"]),(2.5,2.5))
        self.assertAlmostEqual(stats["sd"],1.25**0.5)
        self.assertEqual(stats["longest"],4)

    def test_paragraph(self):
        self.assertEqual(list(sentences("one\r\n\r\ntwo...?!")),[["one"],["two"]])
        self.assertIsNone(inspect_label(b"?!")["lengths"]["sd"])
        with self.assertRaises(UnicodeDecodeError):
            inspect_label(b"\xff")

    def test_files(self):
        jar, chart, shell = sorted(Path("labels").glob("*.txt"))
        self.assertEqual(sentence_starts(jar)[0], {"term":"look","count":2})
        self.assertEqual(sentence_starts(chart)[0]["term"],"follow")
        self.assertEqual(word_frequency(shell)[0]["term"], "shell")
        self.assertEqual(set(sentence_lengths(shell)),{"mean","median","sd"})
