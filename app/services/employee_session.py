"""
Employee session service for managing login sessions and work time tracking.
"""

from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from fastapi import HTTPException, status

from app.models.employee_session import EmployeeSession
from app.schemas.employee_session import (
    EmployeeSessionCreate,
    EmployeeSessionUpdate,
    EmployeeSessionResponse,
    EmployeeSessionSummary,
    WorkSessionStats
)


class EmployeeSessionService:
    """Service class for employee session management operations."""
    
    def __init__(self, db: Session):
        """
        Initialize the employee session service.
        
        Args:
            db: Database session
        """
        self.db = db
    
    def create_session(
        self, 
        employee_id: UUID, 
        session_token: str,
        ip_address: str = None,
        user_agent: str = None,
        device_info: str = None
    ) -> EmployeeSessionResponse:
        """
        Create a new employee session.
        
        Args:
            employee_id: Employee UUID
            session_token: Unique session token
            ip_address: Client IP address
            user_agent: Client user agent
            device_info: Additional device information
            
        Returns:
            EmployeeSessionResponse: Created session information
        """
        # End any existing active sessions for this employee
        self._end_active_sessions(employee_id, reason='new_login')
        
        # Create new session
        session = EmployeeSession(
            employee_id=employee_id,
            session_token=session_token,
            ip_address=ip_address,
            user_agent=user_agent,
            device_info=device_info,
            login_time=datetime.now(timezone.utc),
            last_activity=datetime.now(timezone.utc),
            is_active=True
        )
        
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        
        return EmployeeSessionResponse.model_validate(session)
    
    def get_session_by_token(self, session_token: str) -> Optional[EmployeeSessionResponse]:
        """
        Get a session by its token.
        
        Args:
            session_token: Session token
            
        Returns:
            EmployeeSessionResponse: Session information or None if not found
        """
        session = self.db.query(EmployeeSession).filter(
            EmployeeSession.session_token == session_token
        ).first()
        
        if not session:
            return None
        
        return EmployeeSessionResponse.model_validate(session)
    
    def get_active_session(self, employee_id: UUID) -> Optional[EmployeeSessionResponse]:
        """
        Get the active session for an employee.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            EmployeeSessionResponse: Active session or None if no active session
        """
        session = self.db.query(EmployeeSession).filter(
            and_(
                EmployeeSession.employee_id == employee_id,
                EmployeeSession.is_active == True
            )
        ).first()
        
        if not session:
            return None
        
        # Check if session is expired
        if session.is_expired:
            self._expire_session(session)
            return None
        
        return EmployeeSessionResponse.model_validate(session)
    
    def update_session_activity(self, session_token: str) -> bool:
        """
        Update the last activity timestamp for a session.
        
        Args:
            session_token: Session token
            
        Returns:
            bool: True if session was updated, False if not found or inactive
        """
        session = self.db.query(EmployeeSession).filter(
            EmployeeSession.session_token == session_token
        ).first()
        
        if not session or not session.is_active:
            return False
        
        # Check if session is expired
        if session.is_expired:
            self._expire_session(session)
            return False
        
        session.update_activity()
        self.db.commit()
        
        return True   
 
    def end_session(
        self, 
        session_token: str, 
        reason: str = 'manual'
    ) -> Optional[EmployeeSessionResponse]:
        """
        End an employee session.
        
        Args:
            session_token: Session token
            reason: Reason for ending the session
            
        Returns:
            EmployeeSessionResponse: Updated session information or None if not found
        """
        session = self.db.query(EmployeeSession).filter(
            EmployeeSession.session_token == session_token
        ).first()
        
        if not session:
            return None
        
        session.end_session(reason)
        self.db.commit()
        self.db.refresh(session)
        
        return EmployeeSessionResponse.model_validate(session)
    
    def end_employee_sessions(
        self, 
        employee_id: UUID, 
        reason: str = 'forced'
    ) -> int:
        """
        End all active sessions for an employee.
        
        Args:
            employee_id: Employee UUID
            reason: Reason for ending sessions
            
        Returns:
            int: Number of sessions ended
        """
        return self._end_active_sessions(employee_id, reason)
    
    def get_employee_sessions(
        self,
        employee_id: UUID,
        skip: int = 0,
        limit: int = 100,
        active_only: bool = False
    ) -> List[EmployeeSessionResponse]:
        """
        Get sessions for an employee.
        
        Args:
            employee_id: Employee UUID
            skip: Number of records to skip
            limit: Maximum number of records to return
            active_only: Whether to return only active sessions
            
        Returns:
            List[EmployeeSessionResponse]: List of sessions
        """
        query = self.db.query(EmployeeSession).filter(
            EmployeeSession.employee_id == employee_id
        )
        
        if active_only:
            query = query.filter(EmployeeSession.is_active == True)
        
        sessions = query.order_by(desc(EmployeeSession.login_time)).offset(skip).limit(limit).all()
        
        return [EmployeeSessionResponse.model_validate(session) for session in sessions]
    
    def get_session_summary(self, employee_id: UUID) -> EmployeeSessionSummary:
        """
        Get session summary statistics for an employee.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            EmployeeSessionSummary: Session summary statistics
        """
        # Get session counts
        total_sessions = self.db.query(EmployeeSession).filter(
            EmployeeSession.employee_id == employee_id
        ).count()
        
        active_sessions = self.db.query(EmployeeSession).filter(
            and_(
                EmployeeSession.employee_id == employee_id,
                EmployeeSession.is_active == True
            )
        ).count()
        
        # Get work time statistics
        completed_sessions = self.db.query(EmployeeSession).filter(
            and_(
                EmployeeSession.employee_id == employee_id,
                EmployeeSession.session_duration_seconds.isnot(None)
            )
        ).all()
        
        total_work_seconds = sum(
            session.session_duration_seconds or 0 
            for session in completed_sessions
        )
        total_work_hours = total_work_seconds / 3600
        
        average_duration = 0
        if completed_sessions:
            average_duration = total_work_seconds / len(completed_sessions) / 60  # minutes
        
        # Get last login/logout
        last_session = self.db.query(EmployeeSession).filter(
            EmployeeSession.employee_id == employee_id
        ).order_by(desc(EmployeeSession.login_time)).first()
        
        last_login = last_session.login_time if last_session else None
        last_logout = last_session.logout_time if last_session else None
        
        return EmployeeSessionSummary(
            employee_id=employee_id,
            total_sessions=total_sessions,
            active_sessions=active_sessions,
            total_work_hours=total_work_hours,
            average_session_duration=average_duration,
            last_login=last_login,
            last_logout=last_logout
        )
    
    def get_work_session_stats(
        self,
        start_date: datetime,
        end_date: datetime,
        employee_id: Optional[UUID] = None
    ) -> List[WorkSessionStats]:
        """
        Get work session statistics for a date range.
        
        Args:
            start_date: Start date for statistics
            end_date: End date for statistics
            employee_id: Optional employee filter
            
        Returns:
            List[WorkSessionStats]: Daily work session statistics
        """
        query = self.db.query(EmployeeSession).filter(
            and_(
                EmployeeSession.login_time >= start_date,
                EmployeeSession.login_time <= end_date,
                EmployeeSession.session_duration_seconds.isnot(None)
            )
        )
        
        if employee_id:
            query = query.filter(EmployeeSession.employee_id == employee_id)
        
        sessions = query.all()
        
        # Group by date
        daily_stats = {}
        for session in sessions:
            date_str = session.login_time.date().isoformat()
            
            if date_str not in daily_stats:
                daily_stats[date_str] = {
                    'sessions': [],
                    'employees': set()
                }
            
            daily_stats[date_str]['sessions'].append(session)
            daily_stats[date_str]['employees'].add(session.employee_id)
        
        # Calculate statistics
        stats = []
        for date_str, data in daily_stats.items():
            sessions_list = data['sessions']
            total_sessions = len(sessions_list)
            total_minutes = sum(
                (session.session_duration_seconds or 0) / 60 
                for session in sessions_list
            )
            average_minutes = total_minutes / total_sessions if total_sessions > 0 else 0
            employees_active = len(data['employees'])
            
            stats.append(WorkSessionStats(
                date=date_str,
                total_sessions=total_sessions,
                total_work_minutes=int(total_minutes),
                average_session_minutes=average_minutes,
                employees_active=employees_active
            ))
        
        return sorted(stats, key=lambda x: x.date)
    
    def cleanup_expired_sessions(self) -> int:
        """
        Clean up expired sessions (inactive for more than 8 hours).
        
        Returns:
            int: Number of sessions cleaned up
        """
        expiry_time = datetime.now(timezone.utc) - timedelta(hours=8)
        
        expired_sessions = self.db.query(EmployeeSession).filter(
            and_(
                EmployeeSession.is_active == True,
                EmployeeSession.last_activity < expiry_time
            )
        ).all()
        
        count = 0
        for session in expired_sessions:
            session.end_session('expired')
            count += 1
        
        if count > 0:
            self.db.commit()
        
        return count
    
    def _end_active_sessions(self, employee_id: UUID, reason: str) -> int:
        """
        End all active sessions for an employee.
        
        Args:
            employee_id: Employee UUID
            reason: Reason for ending sessions
            
        Returns:
            int: Number of sessions ended
        """
        active_sessions = self.db.query(EmployeeSession).filter(
            and_(
                EmployeeSession.employee_id == employee_id,
                EmployeeSession.is_active == True
            )
        ).all()
        
        count = 0
        for session in active_sessions:
            session.end_session(reason)
            count += 1
        
        if count > 0:
            self.db.commit()
        
        return count
    
    def _expire_session(self, session: EmployeeSession) -> None:
        """
        Mark a session as expired.
        
        Args:
            session: Session to expire
        """
        session.end_session('expired')
        self.db.commit()
    
    def get_concurrent_sessions_count(self, employee_id: UUID) -> int:
        """
        Get the number of concurrent active sessions for an employee.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            int: Number of active sessions
        """
        return self.db.query(EmployeeSession).filter(
            and_(
                EmployeeSession.employee_id == employee_id,
                EmployeeSession.is_active == True
            )
        ).count()
    
    def get_all_active_sessions(self) -> List[EmployeeSessionResponse]:
        """
        Get all currently active sessions across all employees.
        
        Returns:
            List[EmployeeSessionResponse]: List of active sessions
        """
        sessions = self.db.query(EmployeeSession).filter(
            EmployeeSession.is_active == True
        ).order_by(desc(EmployeeSession.last_activity)).all()
        
        return [EmployeeSessionResponse.model_validate(session) for session in sessions]