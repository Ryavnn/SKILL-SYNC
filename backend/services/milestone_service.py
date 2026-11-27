from app import db
from models.contract import Contract, Milestone, EscrowTransaction
from repositories.contract_repository import ContractRepository
from services.contract_validation_service import ContractValidationService
from services.notification_trigger import trigger_milestone_submitted, trigger_milestone_approved, trigger_payment_released
from datetime import datetime
from sqlalchemy.exc import SQLAlchemyError


class MilestoneService:
    """Business logic for milestone lifecycle within a contract."""

    def __init__(self):
        self.repo = ContractRepository()
        self.validator = ContractValidationService()

    def submit_milestone(self, milestone_id, user_id, submission=None, files=None):
        """Freelancer submits work for a milestone → submitted."""
        milestone = self.repo.get_milestone_by_id(milestone_id)
        if not milestone:
            return {"error": "Milestone not found", "status": 404}

        contract = Contract.query.filter_by(id=milestone.contract_id).with_for_update().populate_existing().first()
        db.session.refresh(milestone)
        if not contract:
            return {"error": "Associated contract not found", "status": 404}

        # Must be active contract
        if contract.status != 'active':
            return {"error": "Contract is not active", "status": 400}

        # Must be the freelancer
        participant_error = self.validator.validate_contract_participant(
            contract, user_id, required_role='freelancer'
        )
        if participant_error:
            return participant_error

        # Validate milestone transition
        transition_error = self.validator.validate_milestone_transition(milestone, 'submitted')
        if transition_error:
            return transition_error

        # Enforce milestone ordering for submission
        order_error = self.validator.validate_milestone_order(milestone, contract)
        if order_error:
            return order_error

        # Check for disputes
        dispute_error = self.validator.validate_milestone_not_disputed(milestone)
        if dispute_error:
            return dispute_error

        from services.work_submission_service import WorkSubmissionService, SubmissionValidationError
        from models.contract import MilestoneAttachment
        storage = WorkSubmissionService()
        try:
            notes, links, prepared = storage.validate(submission, files or [])
        except SubmissionValidationError as error:
            return {'error': str(error), 'status': 400}
        saved_paths = []
        try:
            storage.save(prepared, saved_paths)
            milestone.submission_notes = notes
            milestone.submission_links = links
            for item in prepared:
                milestone.attachments.append(MilestoneAttachment(
                    name=item['name'], storage_name=item['storage_name'],
                    content_type=item['content_type'], size=len(item['contents'])))
            milestone.status = 'submitted'
            milestone.submitted_at = datetime.utcnow()
            db.session.commit()
        except (SQLAlchemyError, OSError):
            db.session.rollback()
            storage.cleanup(saved_paths)
            return {'error': 'Could not save the work submission. Please try again.', 'status': 500}
        trigger_milestone_submitted(milestone, contract)
        return {"data": milestone, "status": 200}

    def approve_milestone(self, milestone_id, user_id):
        """Client approves a milestone → approved → triggers payment release."""
        milestone = self.repo.get_milestone_by_id(milestone_id)
        if not milestone:
            return {"error": "Milestone not found", "status": 404}

        contract = Contract.query.filter_by(id=milestone.contract_id).with_for_update().populate_existing().first()
        db.session.refresh(milestone)
        if not contract:
            return {"error": "Associated contract not found", "status": 404}

        if contract.status != 'active':
            return {"error": "Contract is not active", "status": 400}

        # Must be the client
        participant_error = self.validator.validate_contract_participant(
            contract, user_id, required_role='client'
        )
        if participant_error:
            return participant_error

        # Validate transition
        transition_error = self.validator.validate_milestone_transition(milestone, 'approved')
        if transition_error:
            return transition_error

        # Check for disputes
        dispute_error = self.validator.validate_milestone_not_disputed(milestone)
        if dispute_error:
            return dispute_error

        try:
            milestone.status = 'approved'
            milestone.approved_at = datetime.utcnow()
            from services.escrow_service import EscrowService
            result = EscrowService().release_payment(milestone.id, contract.id, commit=False)
            if 'error' in result:
                db.session.rollback()
                return result
            if self.repo.get_all_milestones_completed(contract.id):
                contract.status = 'completed'
            db.session.commit()
            trigger_milestone_approved(milestone, contract)
            trigger_payment_released(milestone, contract)

            return {"data": milestone, "status": 200}
        except SQLAlchemyError as e:
            db.session.rollback()
            return {"error": str(e), "status": 500}
