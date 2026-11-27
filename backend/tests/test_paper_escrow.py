"""Transactional PostgreSQL tests; all Daraja calls are mocked."""
import os
import unittest
import uuid
from decimal import Decimal
from unittest.mock import patch
from app import create_app, db
from models.user import User
from models.project import Project
from models.contract import Contract, Milestone, EscrowTransaction, Dispute
from models.payment import Payment
from flask_jwt_extended import create_access_token
from services.escrow_service import EscrowService
from services.milestone_service import MilestoneService
from services.contract_service import ContractService
from services.dispute_service import DisputeService
from services.payment_service import PaymentService

@unittest.skipUnless(os.environ.get('RUN_POSTGRES_TESTS') == '1', 'Set RUN_POSTGRES_TESTS=1')
class PaperEscrowTest(unittest.TestCase):
    def setUp(self):
        self.app=create_app(); self.app.config['ESCROW_MODE']='paper'
        self.ctx=self.app.app_context(); self.ctx.push()
        self.engine=db.engine; self.connection=self.engine.connect(); self.transaction=self.connection.begin()
        db.engines[None]=self.connection; db.session.configure(join_transaction_mode='create_savepoint')
        marker=uuid.uuid4().hex
        self.client=User(name='Client',email=f'client-{marker}@example.com',password_hash='test',role='client')
        self.worker=User(name='Worker',email=f'worker-{marker}@example.com',password_hash='test',role='freelancer')
        self.admin=User(name='Admin',email=f'admin-{marker}@example.com',password_hash='test',role='admin')
        db.session.add_all([self.client,self.worker,self.admin]);db.session.flush()
        self.project=Project(client_id=self.client.id,title='Escrow test',description='Temporary escrow test',timeline='one month',assigned_freelancer_id=self.worker.id)
        db.session.add(self.project);db.session.flush()
        self.contract=Contract(project_id=self.project.id,client_id=self.client.id,freelancer_id=self.worker.id,total_amount=Decimal('1000'),status='active')
        db.session.add(self.contract);db.session.flush()
        self.milestones=[Milestone(contract_id=self.contract.id,title='First',amount=Decimal('400'),order=1,status='submitted'), Milestone(contract_id=self.contract.id,title='Second',amount=Decimal('600'),order=2,status='pending')]
        db.session.add_all(self.milestones);db.session.commit()
        self.api=self.app.test_client()
        self.stk=patch('services.mpesa_service.MpesaService.initiate_stk_push',return_value={'success':True,'checkout_request_id':marker,'merchant_request_id':marker}).start()
        self.sandbox=patch('routes.mpesa_routes.controller.mpesa.environment','sandbox');self.sandbox.start()
        self.addCleanup(patch.stopall)
    def tearDown(self):
        db.session.remove();self.transaction.rollback();db.engines[None]=self.engine;self.connection.close();self.ctx.pop()
    def headers(self,user=None):
        return {'Authorization':'Bearer '+create_access_token(identity=str((user or self.client).id))}
    def fund(self):
        return self.api.post('/api/payments/mpesa/stk-push',headers=self.headers(),json={'contract_id':str(self.contract.id),'phone_number':'0712345678'})
    def test_full_project_once_and_callback_cannot_change_demo_credit(self):
        response=self.fund();self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['data']['status'],'demo_funded');self.assertEqual(response.json['data']['amount'],1000)
        self.assertEqual(self.milestones[0].status,'submitted');self.assertEqual(self.milestones[1].status,'funded')
        self.assertEqual(self.fund().status_code,409);self.assertEqual(self.stk.call_count,1)
        payment=Payment.query.filter_by(contract_id=self.contract.id).one()
        for result_code in (1,0,0):
            response=self.api.post('/api/payments/mpesa/callback',json={'Body':{'stkCallback':{'CheckoutRequestID':payment.checkout_request_id,'ResultCode':result_code,'ResultDesc':'Demo callback'}}})
            self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(payment.status,'demo_funded')
        response=self.api.get('/api/payments/mpesa/status/'+str(payment.id),headers=self.headers())
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['data']['payment_mode'],'paper')
        self.assertTrue(response.json['data']['escrow_funded'])
        response=self.api.get('/api/contracts/'+str(self.contract.id),headers=self.headers())
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['data']['paymentMode'],'paper')
        self.assertEqual(response.json['data']['fundingRequired'],'0')
        self.assertEqual(response.json['data']['escrowBalance'],'1000.00')
        self.assertEqual(EscrowService().funding_state(self.contract)['paper_balance'],'1000.00')
        self.assertEqual(EscrowTransaction.query.filter_by(contract_id=self.contract.id,type='deposit').count(),1)
    def test_failed_push_and_unauthorized_never_credit(self):
        self.stk.return_value={'success':False,'error':'Rejected'}
        self.assertEqual(self.fund().status_code,400)
        self.assertEqual(EscrowTransaction.query.filter_by(contract_id=self.contract.id).count(),0)
        response=self.api.post('/api/payments/mpesa/stk-push',headers=self.headers(self.worker),json={'contract_id':str(self.contract.id),'phone_number':'0712345678'})
        self.assertEqual(response.status_code,403)
    def pending_payment(self, is_demo=False, status='pending'):
        payment=Payment(contract_id=self.contract.id,user_id=self.client.id,phone_number='254712345678',amount=Decimal('1000'),is_demo=is_demo,status=status,checkout_request_id=uuid.uuid4().hex)
        db.session.add(payment);db.session.commit()
        return payment
    def test_unconfirmed_legacy_request_is_retired_before_paper_funding(self):
        legacy=self.pending_payment()
        response=self.fund();self.assertEqual(response.status_code,200,response.json)
        db.session.refresh(legacy);self.assertEqual(legacy.status,'superseded')
        self.assertIsNone(legacy.escrow_transaction_id)
        for result_code in (0,1,0):
            response=self.api.post('/api/payments/mpesa/callback',json={'Body':{'stkCallback':{'CheckoutRequestID':legacy.checkout_request_id,'ResultCode':result_code,'ResultDesc':'Late legacy callback'}}})
            self.assertEqual(response.status_code,200,response.json)
        db.session.refresh(legacy);self.assertEqual(legacy.status,'superseded')
        self.assertEqual(EscrowService().funding_state(self.contract)['paper_balance'],'1000.00')
        self.assertEqual(EscrowService().funding_state(self.contract)['live_balance'],'0')
        self.assertEqual(EscrowTransaction.query.filter_by(contract_id=self.contract.id,type='deposit').count(),1)
        self.assertEqual(self.fund().status_code,409)
        self.assertEqual(self.stk.call_count,1)
    def test_same_mode_pending_and_processing_requests_still_block(self):
        pending=self.pending_payment(is_demo=True)
        self.assertEqual(self.fund().status_code,409)
        pending.status='failed';db.session.commit()
        self.pending_payment(status='processing')
        self.assertEqual(self.fund().status_code,409)
        self.stk.assert_not_called()
    def test_live_pending_request_still_blocks_live_mode(self):
        pending=self.pending_payment()
        self.app.config['ESCROW_MODE']='live'
        self.assertEqual(self.fund().status_code,409)
        self.assertEqual(pending.status,'pending')
        self.stk.assert_not_called()
    def test_legacy_request_with_confirmation_is_not_superseded(self):
        pending=self.pending_payment();pending.mpesa_receipt_number=uuid.uuid4().hex;db.session.commit()
        self.assertEqual(self.fund().status_code,409)
        self.assertEqual(pending.status,'pending')
        self.stk.assert_not_called()
    def test_production_stk_forbidden_for_demo(self):
        with patch('routes.mpesa_routes.controller.mpesa.environment','production'):
            self.assertEqual(self.fund().status_code,400)
        self.stk.assert_not_called()
    def test_approval_release_and_earnings(self):
        self.assertEqual(self.fund().status_code,200)
        result=ContractService().approve_milestone(self.milestones[0].id,str(self.client.id));self.assertEqual(result['status'],200,result)
        self.assertEqual(EscrowService().funding_state(self.contract)['paper_balance'],'600.00')
        data=PaymentService().get_freelancer_earnings(str(self.worker.id))['data']
        self.assertEqual(data['paper_earned'],'400.00');self.assertEqual(data['paper_pending'],'600.00');self.assertEqual(data['live_earned'],'0')
        self.assertNotEqual(MilestoneService().approve_milestone(self.milestones[0].id,str(self.client.id))['status'],200)
        self.assertEqual(ContractService().submit_milestone(self.milestones[1].id,str(self.worker.id), {'notes': 'Completed work is ready for review.'})['status'],200)
        self.assertEqual(ContractService().approve_milestone(self.milestones[1].id,str(self.client.id))['status'],200)
        db.session.refresh(self.contract)
        self.assertEqual(self.contract.status,'completed')
        self.assertEqual(EscrowService().funding_state(self.contract)['paper_balance'],'0.00')
        self.assertEqual(PaymentService().get_freelancer_earnings(str(self.worker.id))['data']['paper_earned'],'1000.00')
        self.assertNotEqual(ContractService().approve_milestone(self.milestones[1].id,str(self.client.id))['status'],200)
    def test_insufficient_approval_rolls_back_and_submit_cannot_auto_fund(self):
        result=ContractService().approve_milestone(self.milestones[0].id,str(self.client.id));self.assertEqual(result['status'],400)
        db.session.refresh(self.milestones[0]);self.assertEqual(self.milestones[0].status,'submitted')
        result=ContractService().submit_milestone(self.milestones[1].id,str(self.worker.id), {'notes': 'Completed work is ready for review.'});self.assertEqual(result['status'],400)
        self.assertEqual(self.milestones[1].status,'pending')
    def test_topup_uses_total_deposits_not_spent_balance(self):
        self.fund();ContractService().approve_milestone(self.milestones[0].id,str(self.client.id))
        self.contract.total_amount+=Decimal('100');db.session.commit()
        self.stk.return_value={'success':True,'checkout_request_id':uuid.uuid4().hex}
        response=self.fund();self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['data']['amount'],100)
        self.assertEqual(EscrowService().funding_state(self.contract)['paper_balance'],'700.00')
    def test_live_legacy_cannot_mix_and_refunds_cannot_overdraw(self):
        db.session.add(EscrowTransaction(contract_id=self.contract.id,amount=Decimal('100'),type='deposit',status='completed',is_demo=False));db.session.commit()
        self.assertEqual(self.fund().status_code,409);self.stk.assert_not_called()
        result=EscrowService().refund_payment(self.milestones[0].id,self.contract.id);self.assertEqual(result['status'],400)
    def test_split_stays_in_paper_ledger_and_is_bounded(self):
        self.fund();self.milestones[0].status='disputed'
        dispute=Dispute(milestone_id=self.milestones[0].id,raised_by=self.client.id,reason='Review',status='open');db.session.add(dispute);db.session.commit()
        result=DisputeService().resolve_dispute(dispute.id,str(self.admin.id),'split');self.assertEqual(result['status'],200,result)
        txns=EscrowTransaction.query.filter_by(contract_id=self.contract.id,milestone_id=self.milestones[0].id).all()
        self.assertEqual(sum(t.amount for t in txns),Decimal('400'));self.assertTrue(all(t.is_demo for t in txns))
        self.assertNotEqual(DisputeService().resolve_dispute(dispute.id,str(self.admin.id),'split')['status'],200)
    def test_client_ledger_is_private_but_freelancer_payouts_visible(self):
        rows=[EscrowTransaction(contract_id=self.contract.id,type=kind,amount=Decimal(amount),status='completed',is_demo=True) for kind,amount in [('deposit','1000'),('release','300'),('refund','100')]]
        db.session.add_all(rows)
        # An unrelated contract's deposit and payout must stay private too.
        other_project=Project(client_id=self.admin.id,title='Other project',description='Unrelated ledger',timeline='one month')
        db.session.add(other_project);db.session.flush()
        other_contract=Contract(project_id=other_project.id,client_id=self.admin.id,freelancer_id=self.admin.id,total_amount=Decimal('100'),status='active')
        db.session.add(other_contract);db.session.flush()
        unrelated=[EscrowTransaction(contract_id=other_contract.id,type=kind,amount=Decimal('100'),status='completed',is_demo=True) for kind in ('deposit','release')]
        db.session.add_all(unrelated);db.session.commit()
        own_ids={str(row.id) for row in rows}
        hidden_ids={str(row.id) for row in unrelated}
        for user,expected in [(self.client,own_ids),(self.worker,{str(rows[1].id)})]:
            response=self.api.get('/api/payments/',headers=self.headers(user))
            self.assertEqual(response.status_code,200,response.json)
            returned_ids={row['id'] for row in response.json['data']}
            self.assertEqual(returned_ids & own_ids,expected)
            self.assertFalse(returned_ids & hidden_ids)
            summary=self.api.get('/api/escrow/'+str(self.contract.id),headers=self.headers(user))
            self.assertEqual(summary.status_code,200,summary.json)
            self.assertEqual({row['id'] for row in summary.json['data']['transactions']},expected)
        admin_summary=self.api.get('/api/escrow/'+str(self.contract.id),headers=self.headers(self.admin))
        self.assertEqual(admin_summary.status_code,200,admin_summary.json)
        self.assertEqual({row['id'] for row in admin_summary.json['data']['transactions']},own_ids)
        unauthorized=self.api.get('/api/escrow/'+str(other_contract.id),headers=self.headers(self.worker))
        self.assertEqual(unauthorized.status_code,403)

if __name__=='__main__': unittest.main()
