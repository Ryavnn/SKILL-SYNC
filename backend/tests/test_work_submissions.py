"""Private work submissions use transactional PostgreSQL fixtures and temp disk."""
import io
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from app import create_app, db
from models.user import User
from models.project import Project
from models.contract import Contract, Milestone, MilestoneAttachment, EscrowTransaction
from flask_jwt_extended import create_access_token
from sqlalchemy.exc import SQLAlchemyError

@unittest.skipUnless(os.environ.get('RUN_POSTGRES_TESTS') == '1', 'Set RUN_POSTGRES_TESTS=1')
class WorkSubmissionTest(unittest.TestCase):
    def setUp(self):
        self.app=create_app(); self.temp=tempfile.TemporaryDirectory(); self.app.config['PRIVATE_SUBMISSIONS_DIR']=self.temp.name
        self.ctx=self.app.app_context(); self.ctx.push()
        self.engine=db.engine; self.connection=self.engine.connect(); self.tx=self.connection.begin()
        db.engines[None]=self.connection; db.session.configure(join_transaction_mode='create_savepoint')
        marker=uuid.uuid4().hex
        self.users=[User(name='Submission check',email=f'{role}-{i}-{marker}@example.com',password_hash='test',role=role) for i,role in enumerate(['client','freelancer','admin','freelancer'])]
        db.session.add_all(self.users); db.session.flush()
        self.project=Project(client_id=self.users[0].id,title='Submission test',description='Temporary verification',timeline='one month',assigned_freelancer_id=self.users[1].id)
        db.session.add(self.project); db.session.flush()
        self.contract=Contract(project_id=self.project.id,client_id=self.users[0].id,freelancer_id=self.users[1].id,total_amount=1000,status='active')
        db.session.add(self.contract);db.session.flush()
        self.m=Milestone(contract_id=self.contract.id,title='First',amount=1000,order=1,status='funded')
        db.session.add(self.m);db.session.commit();self.api=self.app.test_client()
    def tearDown(self):
        db.session.remove();self.tx.rollback();db.engines[None]=self.engine;self.connection.close();self.ctx.pop();self.temp.cleanup()
    def headers(self,index=1):
        return {'Authorization':'Bearer '+create_access_token(identity=str(self.users[index].id))}
    def submit(self,data=None,route='contract',index=1):
        url=f'/api/contracts/milestones/{self.m.id}/submit' if route=='contract' else f'/api/milestones/{self.m.id}/submit'
        method=self.api.patch if route=='contract' else self.api.post
        return method(url,headers=self.headers(index),data=data or {'notes':'Completed work'},content_type='multipart/form-data')
    def unchanged(self):
        db.session.refresh(self.m); self.assertEqual(self.m.status,'funded'); self.assertEqual(MilestoneAttachment.query.filter_by(milestone_id=self.m.id).count(),0)
        self.assertFalse(list(Path(self.temp.name).iterdir()))
    def test_valid_submission_contract_response_and_private_download(self):
        db.session.add(EscrowTransaction(contract_id=self.contract.id, amount=1000, type='deposit', status='completed', is_demo=True));db.session.commit()
        response=self.submit({'notes':'Ready for review','links':'["https://example.com/review"]','files':(io.BytesIO(b'hello project'),'../../report.txt')})
        self.assertEqual(response.status_code,200,response.json)
        submission=response.json['data']['submission']; self.assertEqual(submission['notes'],'Ready for review'); self.assertEqual(submission['links'],['https://example.com/review']);self.assertTrue(submission['submittedAt'])
        file=submission['files'][0];self.assertEqual(file['name'],'report.txt');self.assertNotIn('storage_name',file)
        for index in (0,1,2):
            response=self.api.get(file['downloadUrl'],headers=self.headers(index));self.assertEqual(response.status_code,200)
            self.assertEqual(response.data,b'hello project');self.assertIn('attachment',response.headers['Content-Disposition']);self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff');response.close()
        self.assertEqual(self.api.get(file['downloadUrl'],headers=self.headers(3)).status_code,403)
        self.assertEqual(self.api.get(file['downloadUrl']).status_code,401)
        for public in ('/uploads/report.txt','/uploads/../private_submissions/report.txt'):
            self.assertEqual(self.api.get(public).status_code,404)
        response=self.api.get(f'/api/contracts/{self.contract.id}',headers=self.headers(0));self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['data']['milestones'][0]['submission']['files'][0]['id'],file['id'])
        approved=self.api.patch(f'/api/contracts/milestones/{self.m.id}/approve',headers=self.headers(0))
        self.assertEqual(approved.status_code,200,approved.json)
        from services.escrow_service import EscrowService
        self.assertEqual(EscrowService().funding_state(self.contract)['paper_balance'],'0.00')
        self.assertEqual(self.contract.status,'completed')
        self.assertEqual(EscrowTransaction.query.filter_by(contract_id=self.contract.id,type='release').one().amount,1000)
        self.assertEqual(self.submit().status_code,400)
    def test_notes_only_json_canonical_alias(self):
        response=self.api.post(f'/api/milestones/{self.m.id}/submit',headers=self.headers(),json={'notes':'Ready for client review','links':[]})
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['data']['submission']['files'],[])
    def test_invalid_inputs_leave_no_submission_or_files(self):
        for data in ({'notes':' '},{'links':'not-json'},{'links':'["javascript:alert(1)"]'},{'notes':'x'*10001},{'files':(io.BytesIO(b'unsafe'),'work.html')},{'files':(io.BytesIO(b''),'empty.txt')},{'files':[(io.BytesIO(b'hi'),f'{i}.txt') for i in range(6)]},{'files':(io.BytesIO(b'x'*(10*1024*1024+1)),'big.zip')}):
            response=self.submit(data);self.assertEqual(response.status_code,400,response.json);self.unchanged()
    def test_wrong_owner_order_and_unfunded_do_not_store(self):
        self.assertEqual(self.submit(index=0).status_code,403);self.unchanged()
        self.assertEqual(self.submit(index=3).status_code,403);self.unchanged()
        self.m.status='pending';db.session.commit();self.assertEqual(self.submit().status_code,400);self.assertEqual(self.m.status,'pending')
        self.m.status='funded';self.m.order=2
        db.session.add(Milestone(contract_id=self.contract.id,title='Previous',amount=1,order=1,status='submitted'));db.session.commit()
        self.assertEqual(self.submit().status_code,400);self.unchanged()
    def test_disk_and_db_failures_clean_only_owned_files(self):
        from services.work_submission_service import WorkSubmissionService
        original=WorkSubmissionService.save
        def partial_fail(storage,prepared,paths):
            original(storage,prepared,paths);raise OSError('simulated full disk')
        with patch.object(WorkSubmissionService,'save',partial_fail):
            response=self.submit({'files':(io.BytesIO(b'work'),'report.txt')});self.assertEqual(response.status_code,500)
        self.unchanged()
        with patch.object(db.session,'commit',side_effect=SQLAlchemyError('simulated DB failure')):
            response=self.submit({'files':(io.BytesIO(b'work'),'report.txt')});self.assertEqual(response.status_code,500)
        self.unchanged()
    def test_filename_collision_preserves_existing_file(self):
        from services.work_submission_service import WorkSubmissionService
        path=Path(self.temp.name)/'existing.txt';path.write_bytes(b'existing')
        with patch.object(WorkSubmissionService,'validate',return_value=('',[],[{'name':'report.txt','contents':b'new','storage_name':'existing.txt','content_type':'text/plain'}])):
            self.assertEqual(self.submit().status_code,500)
        self.assertEqual(path.read_bytes(),b'existing');self.assertEqual(self.m.status,'funded')
    def test_mismatched_or_traversal_file_route_not_found(self):
        response=self.submit({'files':(io.BytesIO(b'work'),'report.txt')});self.assertEqual(response.status_code,200,response.json)
        file=response.json['data']['submission']['files'][0]
        self.assertEqual(self.api.get(f'/api/milestones/{uuid.uuid4()}/files/{file["id"]}',headers=self.headers()).status_code,404)
        self.assertEqual(self.api.get(f'/api/milestones/{self.m.id}/files/../../.env',headers=self.headers()).status_code,404)

if __name__=='__main__': unittest.main()
