"""
M-Pesa Payment Controller — Handles M-Pesa payment endpoints.

Endpoints:
  - POST /api/payments/mpesa/stk-push: Initiate payment
  - POST /api/payments/mpesa/callback: M-Pesa callback handler
  - GET /api/payments/status/<payment_id>: Check payment status
"""

from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.mpesa_service import MpesaService
from services.escrow_service import EscrowService
from repositories.payment_repository import PaymentRepository
from repositories.contract_repository import ContractRepository
from services.contract_validation_service import ContractValidationService
from decimal import Decimal


class MpesaPaymentController:
    """Handles M-Pesa payment operations."""

    def __init__(self):
        self.mpesa = MpesaService()
        self.payment_repo = PaymentRepository()
        self.contract_repo = ContractRepository()
        self.escrow = EscrowService()
        self.validator = ContractValidationService()

    # ──────────────────────────────────────────────────────────────
    # STK Push Initiation
    # ──────────────────────────────────────────────────────────────

    @jwt_required()
    def initiate_stk_push(self):
        from flask import current_app
        from app import db
        from models.contract import Contract
        from models.payment import Payment
        import uuid
        data = request.get_json(silent=True) or {}
        try:
            contract_id = uuid.UUID(str(data.get('contract_id')))
        except (ValueError, TypeError):
            return jsonify(message='A valid contract_id is required'), 400
        phone = self.mpesa._format_phone_number(str(data.get('phone_number', '')))
        if not phone:
            return jsonify(message='A valid phone_number is required'), 400
        contract = Contract.query.filter_by(id=contract_id).with_for_update().populate_existing().first()
        if not contract:
            return jsonify(message='Contract not found'), 404
        error = self.validator.validate_contract_participant(contract, get_jwt_identity(), required_role='client')
        if error:
            return jsonify(message=error['error']), error['status']
        if contract.status != 'active':
            return jsonify(message='Contract must be active to fund'), 400
        mode = current_app.config.get('ESCROW_MODE', 'live')
        if mode not in ('paper', 'live'):
            return jsonify(message='Invalid escrow mode configuration'), 503
        if mode == 'paper' and self.mpesa.environment != 'sandbox':
            return jsonify(message='Paper escrow requires the M-Pesa sandbox'), 400
        state = self.escrow.funding_state(contract)
        if Decimal(state['total_funded']) > 0 and state['payment_mode'] != mode:
            return jsonify(message='Cannot mix paper and live funds on this project'), 409
        required = Decimal(state['funding_required'])
        if required <= 0:
            return jsonify(message='Project is already fully funded'), 409
        pending = Payment.query.filter(
            Payment.contract_id == contract.id,
            Payment.status.in_(['pending', 'processing'])
        ).all()
        # A pre-paper STK request is not an escrow deposit. Keep its history,
        # but retire an unconfirmed legacy request when switching to paper mode.
        supersedable = [p for p in pending if mode == 'paper' and not p.is_demo
                        and p.status == 'pending' and not p.escrow_transaction_id
                        and not p.mpesa_receipt_number and p.result_code not in ('0', 0)]
        if any(p not in supersedable for p in pending):
            return jsonify(message='A funding request is already pending for this project'), 409
        for old_payment in supersedable:
            old_payment.status = 'superseded'
            old_payment.result_desc = 'Superseded by paper escrow funding; this unconfirmed live request cannot credit escrow.'
        payment = Payment(contract_id=contract.id, user_id=contract.client_id, phone_number=phone, amount=required, is_demo=mode == 'paper', status='pending')
        db.session.add(payment)
        db.session.flush()
        result = self.mpesa.initiate_stk_push(phone_number=phone, amount=float(required), account_reference=f'Contract-{contract.id}', transaction_desc='SkillSync project escrow demo' if payment.is_demo else 'SkillSync project escrow')
        if not result.get('success') or not result.get('checkout_request_id'):
            payment.status = 'failed'
            payment.result_desc = result.get('error', 'STK request was not accepted')
            db.session.commit()
            return jsonify(message=payment.result_desc), 400
        payment.checkout_request_id = result['checkout_request_id']
        payment.merchant_request_id = result.get('merchant_request_id')
        if payment.is_demo:
            funded = self.escrow.fund_escrow_after_payment(payment.id, contract.id, commit=False)
            if 'error' in funded:
                db.session.rollback()
                return jsonify(message=funded['error']), funded['status']
            payment.status = 'demo_funded'
            payment.result_desc = 'STK request accepted; paper escrow credited. No real payment confirmed.'
            payment.completed_at = db.func.now()
        db.session.commit()
        state = self.escrow.funding_state(contract)
        return jsonify(status='success', data={'payment_id': str(payment.id), 'checkout_request_id': payment.checkout_request_id, 'status': payment.status, 'payment_mode': mode, 'escrow_funded': payment.is_demo, 'amount': float(required), 'escrow_balance': state['balance'], 'message': payment.result_desc or 'STK sent; awaiting payment confirmation'}), 200

    def handle_mpesa_callback(self):
        """
        POST /api/payments/mpesa/callback
        
        Receives M-Pesa payment confirmation.
        
        NO JWT REQUIRED - This is called by Safaricom servers.
        
        Process:
        1. Parse callback data
        2. Find payment by CheckoutRequestID
        3. If successful: Fund escrow
        4. If failed: Mark payment as failed
        5. Return acknowledgment to M-Pesa
        """
        try:
            callback_data = request.get_json()

            # Process callback
            result = self.mpesa.process_callback(callback_data)

            # Find payment by CheckoutRequestID
            checkout_request_id = result.get('checkout_request_id')
            if not checkout_request_id:
                return jsonify({
                    "ResultCode": 1,
                    "ResultDesc": "Invalid callback data"
                }), 400

            payment = self.payment_repo.get_payment_by_checkout_request_id(checkout_request_id)
            if not payment:
                return jsonify({
                    "ResultCode": 1,
                    "ResultDesc": "Payment not found"
                }), 404

            # Serialize callbacks against a funding-mode switch, then reload
            # the payment so an in-flight callback cannot revive a retired STK.
            from app import db
            from models.contract import Contract
            Contract.query.filter_by(id=payment.contract_id).with_for_update().first()
            db.session.refresh(payment)

            if payment.status == 'superseded':
                return jsonify(ResultCode=0, ResultDesc='Superseded request acknowledged; escrow unchanged'), 200

            # Paper credit is final at accepted STK request, regardless of callback result.
            if payment.is_demo:
                return jsonify(ResultCode=0, ResultDesc='Demo callback acknowledged; paper balance unchanged'), 200

            # Payment already processed
            if payment.status in ['completed', 'failed']:
                return jsonify({
                    "ResultCode": 0,
                    "ResultDesc": "Callback already processed"
                }), 200

            # Payment successful
            if result.get('success'):
                # Mark payment as processing
                self.payment_repo.mark_payment_processing(str(payment.id))

                # Fund escrow
                escrow_result = self.escrow.fund_escrow_after_payment(
                    payment_id=str(payment.id),
                    contract_id=str(payment.contract_id)
                )

                if "error" in escrow_result:
                    # Escrow funding failed - mark payment as failed
                    self.payment_repo.mark_payment_failed(
                        payment_id=str(payment.id),
                        result_code='500',
                        result_desc=f"Escrow funding failed: {escrow_result['error']}"
                    )

                    return jsonify({
                        "ResultCode": 1,
                        "ResultDesc": "Escrow funding failed"
                    }), 500

                # Mark payment as completed
                self.payment_repo.mark_payment_completed(
                    payment_id=str(payment.id),
                    mpesa_receipt_number=result.get('mpesa_receipt_number', ''),
                    result_code=result.get('result_code', '0'),
                    result_desc=result.get('result_desc', 'Success')
                )

                return jsonify({
                    "ResultCode": 0,
                    "ResultDesc": "Payment processed successfully"
                }), 200

            else:
                # Payment failed
                self.payment_repo.mark_payment_failed(
                    payment_id=str(payment.id),
                    result_code=result.get('result_code', '1'),
                    result_desc=result.get('result_desc', 'Payment failed')
                )

                return jsonify({
                    "ResultCode": 0,
                    "ResultDesc": "Callback acknowledged"
                }), 200

        except Exception as e:
            print(f"M-Pesa Callback Error: {str(e)}")
            return jsonify({
                "ResultCode": 1,
                "ResultDesc": f"Server error: {str(e)}"
            }), 500

    # ──────────────────────────────────────────────────────────────
    # Payment Status Check
    # ──────────────────────────────────────────────────────────────

    @jwt_required()
    def get_payment_status(self, payment_id):
        """
        GET /api/payments/status/<payment_id>
        
        Check status of a payment.
        
        Response:
        {
            "status": "success",
            "data": {
                "payment_id": "uuid",
                "status": "pending|processing|completed|failed",
                "amount": "1000.00",
                "phone_number": "254712345678",
                "mpesa_receipt_number": "ABC123",
                "result_desc": "...",
                "created_at": "...",
                "completed_at": "..."
            }
        }
        """
        user_id = get_jwt_identity()

        payment = self.payment_repo.get_payment_by_id(payment_id)
        if not payment:
            return jsonify({
                "status": "error",
                "message": "Payment not found"
            }), 404

        # Verify user owns this payment
        if str(payment.user_id) != str(user_id):
            return jsonify({
                "status": "error",
                "message": "Unauthorized"
            }), 403

        return jsonify({
            "status": "success",
            "data": {
                "payment_id": str(payment.id),
                "contract_id": str(payment.contract_id),
                "status": payment.status,
                "payment_mode": "paper" if payment.is_demo else "live",
                "escrow_funded": bool(payment.escrow_transaction_id),
                "amount": str(payment.amount),
                "phone_number": payment.phone_number,
                "mpesa_receipt_number": payment.mpesa_receipt_number,
                "result_desc": payment.result_desc,
                "created_at": payment.created_at.isoformat() if payment.created_at else None,
                "completed_at": payment.completed_at.isoformat() if payment.completed_at else None
            },
            "message": "Payment status retrieved"
        }), 200
