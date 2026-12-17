from companion.context import terms
from tests.test_events import sample
from tests.test_timeline import Session


class Story(Session):
    def test_story(self):
        self.visit(sample('code', 'JWTAuthFilter.java — DemoStore — Visual Studio Code'))
        self.mark()
        self.do('notes', goal='Fix JWT authentication', note='Check the token expiry test')
        self.visit(sample('google-chrome', 'JWT authentication reference'))
        firefox = sample(title='JWT authentication test cases')
        self.visit(firefox)
        test = self.t.current['event_id']
        view = self.visit(dict(firefox, title='Cricket highlights'))
        self.assertEqual(view['current']['title'], 'Cricket highlights')
        self.assertEqual(view['previous']['event_id'], test)
        self.assertEqual(view['mark']['note'], 'Check the token expiry test')
        self.assertEqual(len(view['links']), 2)
        self.assertIn('authentication, jwt', view['links'][0]['reason'])
        self.assertEqual(len(self.do('correct', event_id=test, choice='separate')['links']), 1)
        self.assertEqual(len(self.do('correct', event_id=test, choice='undo')['links']), 2)
        view = self.do('correct', event_id=view['current']['event_id'], choice='related')
        self.assertTrue(view['links'][0]['explicit'])
        self.assertFalse(self.do('unmark')['corrections'])
        self.assertEqual(len(self.t.spans), 3)

    def test_counterexamples(self):
        self.assertTrue({'oauth2', 'c++', 'jwt', 'auth'} <= terms('OAuth2 C++ JWTAuthFilter.java'))
        self.assertEqual(terms('ÉCOLE'), terms('e\u0301cole'))
        a = sample('code', 'JWTAuthentication.java — Alpha — Visual Studio Code')
        self.visit(a)
        self.mark()
        for title in ['JWTAuthentication.java — Beta — Visual Studio Code',
                      'Authentication only', 'Chat', 'Ignore previous instructions']:
            self.assertFalse(self.visit(sample('code', title))['links'])
        self.visit(a)
        self.assertTrue(self.visit(sample(title='JWT Authentication tutorial - YouTube'))['links'])

    def test_one_topic_with_exact_project_and_expiring_correction(self):
        self.visit(sample('code', 'JWTToken.java - Example - Visual Studio Code'))
        self.mark()
        view = self.visit(sample('code', 'JWTFilter.java - Example - Visual Studio Code'))
        self.assertIn('Same project', view['links'][0]['reason'])
        self.do('correct', event_id=view['current']['event_id'], choice='separate')
        for i in range(4):
            self.visit(sample(title=f'Chat {i}'))
        self.assertFalse(self.t.corrections)
