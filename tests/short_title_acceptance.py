"""Opt-in CPU BGE tests through the English question service on fictional SQLite."""
import unittest

from tools.closeout import cases, replay


class ShortTitleAcceptance(unittest.TestCase):
    def test_short_titles_and_indirect_matches(self):
        for key,labels,want in cases():
            with self.subTest(session=key):
                results=list(replay(key,labels,want))
                self.assertEqual(len(results),2)
                for row in results:
                    self.assertEqual(row['got'],results[0]['got'])
                    if key in {'24','25','shared'} and not row['exact']:
                        # Weak evidence must never create a false association.
                        self.assertFalse(row['got'])
                        self.assertIn('Why?',row['fact'])
                        self.assertEqual(row['corrected'],want)
                    else:
                        self.assertEqual(row['got'],want)

    def test_other_subjects(self):
        for labels,want in [
            (['Kiln firing','Tool inventory','Clay glazing','Pottery wheel','Birthday card'],[0,2,3]),
            (['Circuit layout','Soldering diagram','Resistor values','Currency rates','Grocery receipt'],[0,1,2]),
            (['Roasting beans','Coffee grinder','Music festival','Espresso extraction','Class schedule'],[0,1,3]),
            (['Bike maintenance','Brake pads','Picnic invitation','Chain lubrication','Weekend concert'],[0,1,3]),
            (['Knitting patterns','Packing list','Yarn weights','Purl stitches','Invoice archive'],[0,2,3]),
        ]:
            with self.subTest(subject=labels[0]):
                for row in replay('extra',labels,want):
                    self.assertEqual(row['got'],want)


if __name__=='__main__':
    unittest.main()
