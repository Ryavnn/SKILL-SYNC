"""Marketplace availability must not hide an owner's or assignee's work."""
import unittest
import os
import uuid

from flask_jwt_extended import create_access_token

from app import create_app, db
from models.project import Project
from models.user import User


@unittest.skipUnless(os.environ.get('RUN_POSTGRES_TESTS') == '1', 'Set RUN_POSTGRES_TESTS=1 for transactional PostgreSQL integration checks')
class MarketplaceVisibilityTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.context = self.app.app_context()
        self.context.push()
        self.engine = db.engine
        self.connection = self.engine.connect()
        self.transaction = self.connection.begin()
        db.engines[None] = self.connection
        db.session.configure(join_transaction_mode='create_savepoint')
        marker = uuid.uuid4().hex
        self.owner = User(name='Owner', email=f'owner-{marker}@example.com', password_hash='test', role='client')
        self.other = User(name='Other', email=f'other-{marker}@example.com', password_hash='test', role='client')
        self.worker = User(name='Worker', email=f'worker-{marker}@example.com', password_hash='test', role='freelancer')
        self.admin = User(name='Admin', email=f'admin-{marker}@example.com', password_hash='test', role='admin')
        db.session.add_all([self.owner, self.other, self.worker, self.admin])
        db.session.flush()
        self.projects = {}
        for title, status, assigned in [
            ('Available project', 'open', None),
            ('Assigned but open', 'open', self.worker.id),
            ('Work in progress', 'in_progress', self.worker.id),
            ('Completed project', 'completed', self.worker.id),
            ('Closed unassigned', 'cancelled', None),
        ]:
            project = Project(title=title, description='A temporary verification project',
                              timeline='one month', client_id=self.owner.id,
                              status=status, assigned_freelancer_id=assigned)
            db.session.add(project)
            self.projects[title] = project
        db.session.commit()
        self.api = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        self.transaction.rollback()
        db.engines[None] = self.engine
        self.connection.close()
        self.context.pop()

    def headers(self, user):
        return {'Authorization': 'Bearer ' + create_access_token(identity=str(user.id))}

    def titles(self, path, user):
        response = self.api.get(path, headers=self.headers(user))
        self.assertEqual(response.status_code, 200, response.json)
        fixture_ids = {str(project.id) for project in self.projects.values()}
        return {project['title'] for project in response.json['data'] if project['id'] in fixture_ids}

    def test_marketplace_only_contains_open_unassigned(self):
        for user in (self.worker, self.owner, self.admin):
            self.assertEqual(self.titles('/api/projects?marketplace=true', user), {'Available project'})
        self.assertEqual(self.titles('/api/projects?marketplace=true&status=in_progress', self.worker), set())
        self.assertEqual(self.titles('/api/projects?marketplace=true', self.other), set())

    def test_owner_and_workspace_keep_assigned_projects(self):
        self.assertEqual(self.titles('/api/projects', self.owner), set(self.projects))
        self.assertEqual(self.titles('/api/freelancers/projects', self.worker),
                         {'Assigned but open', 'Work in progress', 'Completed project'})
        self.assertEqual(self.titles('/api/projects', self.admin), set(self.projects))

    def test_new_assignment_removes_project_without_deleting_it(self):
        available = self.projects['Available project']
        self.assertIn(available.title, self.titles('/api/projects?marketplace=true', self.worker))
        available.assigned_freelancer_id = self.worker.id
        db.session.commit()
        self.assertNotIn(available.title, self.titles('/api/projects?marketplace=true', self.worker))
        self.assertIn(available.title, self.titles('/api/projects', self.owner))
        self.assertIn(available.title, self.titles('/api/freelancers/projects', self.worker))


if __name__ == '__main__':
    unittest.main()
