from app import db
from repositories.admin_repository import AdminRepository
from models.analytics_summary import AnalyticsSummary

class AnalyticsService:
    """Service for platform-wide data aggregation and insights."""

    def __init__(self):
        self.repo = AdminRepository()

    def update_analytics(self):
        """Forces an aggregation of all platform data and updates the AnalyticsSummary table."""
        stats = self.repo.get_platform_stats()
        revenue = self.repo.get_revenue_stats()
        
        # Calculate dispute rate
        dispute_rate = 0.0
        if stats["total_contracts"] > 0:
            dispute_rate = round((stats["open_disputes"] / stats["total_contracts"]) * 100, 2)
            
        summary = AnalyticsSummary.query.get(1)
        if not summary:
            summary = AnalyticsSummary(id=1)
            db.session.add(summary)
            
        summary.total_users = stats["total_users"]
        summary.total_projects = stats["total_projects"]
        summary.dispute_rate = dispute_rate
        summary.total_revenue = revenue["total_payouts"] # We'll consider payouts to freelancers as platform 'revenue' going through the system, or adjust as needed
        summary.total_volume = revenue["total_volume"]
        summary.in_escrow = revenue["in_escrow"]
        
        db.session.commit()
        return summary

    def get_dashboard_overview(self):
        stats = self.repo.get_platform_stats()
        return {'data': {**stats, **self.repo.get_revenue_stats(), 'dispute_rate': round(stats['open_disputes'] / stats['total_contracts'] * 100, 2) if stats['total_contracts'] else 0}, 'status': 200}
