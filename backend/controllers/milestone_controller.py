from flask import request, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.milestone_service import MilestoneService
from schemas.contract_schema import MilestoneResponseSchema


class MilestoneController:
    """Orchestrates milestone submission and approval endpoints."""

    def __init__(self):
        self.milestone_service = MilestoneService()
        self.response_schema = MilestoneResponseSchema()

    @jwt_required()
    def submit_milestone(self, id):
        user_id = get_jwt_identity()
        from services.work_submission_service import WorkSubmissionService, SubmissionValidationError
        try:
            submission, files = WorkSubmissionService.request_payload()
        except SubmissionValidationError as error:
            return {'error': str(error), 'status': 400}, 400
        result = self.milestone_service.submit_milestone(id, user_id, submission, files)

        if "error" in result:
            return {"error": result["error"], "status": result["status"]}, result["status"]

        return {
            "data": self.response_schema.dump(result["data"]),
            "status": 200
        }, 200

    @jwt_required()
    def download_file(self, milestone_id, file_id):
        from models.contract import MilestoneAttachment
        from services.work_submission_service import WorkSubmissionService
        from services.contract_validation_service import ContractValidationService
        attachment = MilestoneAttachment.query.filter_by(id=file_id, milestone_id=milestone_id).first()
        if not attachment:
            return {'error': 'Submission file not found'}, 404
        error = ContractValidationService.validate_contract_participant(attachment.milestone.contract, get_jwt_identity())
        if error:
            return {'error': error['error']}, error['status']
        root = WorkSubmissionService.root()
        path = (root / attachment.storage_name).resolve()
        if path.parent != root or not path.is_file():
            return {'error': 'Submission file not found'}, 404
        response = send_file(path, as_attachment=True, download_name=attachment.name, mimetype='application/octet-stream', conditional=False)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    @jwt_required()
    def approve_milestone(self, id):
        user_id = get_jwt_identity()
        result = self.milestone_service.approve_milestone(id, user_id)

        if "error" in result:
            return {"error": result["error"], "status": result["status"]}, result["status"]

        return {
            "data": self.response_schema.dump(result["data"]),
            "status": 200
        }, 200
