from typing import Dict, Any, List
from auth.google_auth import GoogleAuth
from services.schedule_service import ScheduleService
from services.reschedule_service import RescheduleService
from services.cancel_service import CancelService

class BatchService:
    """Service for batch operations on multiple meetings"""
    
    def __init__(self, auth: GoogleAuth):
        self.auth = auth
        self.schedule_service = ScheduleService(auth)
        self.reschedule_service = RescheduleService(auth)
        self.cancel_service = CancelService(auth)
    
    def batch_schedule_meetings(self, meetings: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Schedule multiple meetings at once
        
        Args:
            meetings: List of meeting dictionaries with schedule parameters
            
        Returns:
            Dict containing results for each meeting
        """
        results = []
        successful = 0
        failed = 0
        
        for i, meeting in enumerate(meetings, 1):
            try:
                result = self.schedule_service.schedule_meeting(
                    title=meeting.get('title'),
                    start_time=meeting.get('start_time'),
                    end_time=meeting.get('end_time'),
                    description=meeting.get('description', ''),
                    attendees=meeting.get('attendees', []),
                    add_meet_link=meeting.get('add_meet_link', True),
                    location=meeting.get('location', '')
                )
                
                results.append({
                    "meeting_number": i,
                    "status": "success",
                    "result": result
                })
                successful += 1
                
            except Exception as e:
                results.append({
                    "meeting_number": i,
                    "status": "failed",
                    "error": str(e),
                    "meeting_title": meeting.get('title', 'Unknown')
                })
                failed += 1
        
        return {
            "success": True,
            "operation": "batch_schedule",
            "total_meetings": len(meetings),
            "successful": successful,
            "failed": failed,
            "results": results
        }
    
    def batch_reschedule_meetings(self, reschedules: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Reschedule multiple meetings at once
        
        Args:
            reschedules: List of reschedule dictionaries with event_id and new times
            
        Returns:
            Dict containing results for each reschedule
        """
        results = []
        successful = 0
        failed = 0
        
        for i, reschedule in enumerate(reschedules, 1):
            try:
                result = self.reschedule_service.reschedule_meeting(
                    event_id=reschedule.get('event_id'),
                    new_start_time=reschedule.get('new_start_time'),
                    new_end_time=reschedule.get('new_end_time'),
                    notify_attendees=reschedule.get('notify_attendees', True)
                )
                
                results.append({
                    "meeting_number": i,
                    "status": "success",
                    "result": result
                })
                successful += 1
                
            except Exception as e:
                results.append({
                    "meeting_number": i,
                    "status": "failed",
                    "error": str(e),
                    "event_id": reschedule.get('event_id', 'Unknown')
                })
                failed += 1
        
        return {
            "success": True,
            "operation": "batch_reschedule",
            "total_meetings": len(reschedules),
            "successful": successful,
            "failed": failed,
            "results": results
        }
    
    def batch_cancel_meetings(self, cancellations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Cancel multiple meetings at once
        
        Args:
            cancellations: List of cancellation dictionaries with event_id
            
        Returns:
            Dict containing results for each cancellation
        """
        results = []
        successful = 0
        failed = 0
        
        for i, cancellation in enumerate(cancellations, 1):
            try:
                result = self.cancel_service.cancel_meeting(
                    event_id=cancellation.get('event_id'),
                    notify_attendees=cancellation.get('notify_attendees', True),
                    cancellation_message=cancellation.get('cancellation_message', '')
                )
                
                if result.get('success'):
                    results.append({
                        "meeting_number": i,
                        "status": "success",
                        "result": result
                    })
                    successful += 1
                else:
                    results.append({
                        "meeting_number": i,
                        "status": "failed",
                        "error": result.get('error', 'Unknown error'),
                        "event_id": cancellation.get('event_id', 'Unknown')
                    })
                    failed += 1
                
            except Exception as e:
                results.append({
                    "meeting_number": i,
                    "status": "failed",
                    "error": str(e),
                    "event_id": cancellation.get('event_id', 'Unknown')
                })
                failed += 1
        
        return {
            "success": True,
            "operation": "batch_cancel",
            "total_meetings": len(cancellations),
            "successful": successful,
            "failed": failed,
            "results": results
        }