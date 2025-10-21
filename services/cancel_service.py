from typing import Dict, Any, Optional
from auth.google_auth import GoogleAuth
from config.settings import Settings

class CancelService:
    """Service for canceling calendar events"""
    
    def __init__(self, auth: GoogleAuth):
        self.auth = auth
        self.calendar_id = Settings.DEFAULT_CALENDAR_ID
    
    def cancel_meeting(
        self,
        event_id: str,
        notify_attendees: bool = True,
        cancellation_message: str = ""
    ) -> Dict[str, Any]:
        """
        Cancel/delete a calendar meeting
        
        Args:
            event_id: Google Calendar event ID
            notify_attendees: Whether to send cancellation notifications
            cancellation_message: Optional message to include in cancellation
            
        Returns:
            Dict containing cancellation confirmation details
        """
        
        # First, get event details before deletion (for confirmation)
        get_endpoint = f"/calendars/{self.calendar_id}/events/{event_id}"
        
        try:
            event = self.auth.make_api_request('GET', get_endpoint)
            
            # Check if already cancelled
            if event.get('status') == 'cancelled':
                return {
                    "success": False,
                    "error": "This event is already cancelled",
                    "event_id": event_id,
                    "title": event.get('summary', 'Unknown')
                }
            
            event_title = event.get('summary', 'Unknown')
            event_start = event.get('start', {}).get('dateTime', 'Unknown')
            event_attendees = [att.get('email') for att in event.get('attendees', [])]
            
        except Exception as e:
            error_msg = str(e)
            # Handle 410 (deleted) or 404 (not found) errors
            if '410' in error_msg or 'deleted' in error_msg.lower():
                return {
                    "success": False,
                    "error": "This event has already been deleted from the calendar",
                    "event_id": event_id
                }
            elif '404' in error_msg or 'not found' in error_msg.lower():
                return {
                    "success": False,
                    "error": "Event not found. It may have been deleted or the ID is incorrect",
                    "event_id": event_id
                }
            else:
                raise ValueError(f"Unable to access event: {error_msg}")
        
        # Delete the event
        delete_endpoint = f"/calendars/{self.calendar_id}/events/{event_id}"
        if notify_attendees:
            delete_endpoint += "?sendUpdates=all"
        
        try:
            # If there's a cancellation message and we want to notify, try to update first
            if cancellation_message and notify_attendees:
                try:
                    # Try to update event with cancellation message before deleting
                    event['status'] = 'cancelled'
                    event['description'] = f"{event.get('description', '')}\n\n❌ Cancellation reason: {cancellation_message}"
                    update_endpoint = f"/calendars/{self.calendar_id}/events/{event_id}?sendUpdates=all"
                    self.auth.make_api_request('PATCH', update_endpoint, event)
                except:
                    # If update fails, continue with delete anyway
                    pass
            
            # Now delete
            result = self.auth.make_api_request('DELETE', delete_endpoint)
            
            return {
                "success": True,
                "event_id": event_id,
                "title": event_title,
                "start_time": event_start,
                "status": "cancelled",
                "attendees_notified": notify_attendees,
                "cancellation_message": cancellation_message if cancellation_message else "No message provided",
                "deleted_at": event.get('updated'),
                "attendees_count": len(event_attendees)
            }
        except Exception as e:
            error_msg = str(e)
            # If it's a 410 error, the event is already deleted - return success
            if '410' in error_msg or 'deleted' in error_msg.lower():
                return {
                    "success": True,
                    "event_id": event_id,
                    "title": event_title,
                    "start_time": event_start,
                    "status": "cancelled",
                    "attendees_notified": False,
                    "cancellation_message": "Event was already deleted",
                    "deleted_at": event.get('updated'),
                    "attendees_count": len(event_attendees)
                }
            else:
                return {
                    "success": False,
                    "error": f"Failed to delete event: {str(e)}",
                    "event_id": event_id
                }
    
    def soft_cancel_meeting(
        self,
        event_id: str,
        cancellation_message: str = "This meeting has been cancelled"
    ) -> Dict[str, Any]:
        """
        Soft cancel - marks event as cancelled but keeps it in calendar
        
        Args:
            event_id: Google Calendar event ID
            cancellation_message: Cancellation reason
            
        Returns:
            Dict containing cancellation details
        """
        get_endpoint = f"/calendars/{self.calendar_id}/events/{event_id}"
        event = self.auth.make_api_request('GET', get_endpoint)
        
        if not event:
            raise ValueError(f"Event with ID {event_id} not found")
        
        # Update event status to cancelled
        event['status'] = 'cancelled'
        event['summary'] = f"[CANCELLED] {event.get('summary', '')}"
        event['description'] = f"{event.get('description', '')}\n\n❌ CANCELLED: {cancellation_message}"
        
        update_endpoint = f"/calendars/{self.calendar_id}/events/{event_id}?sendUpdates=all"
        result = self.auth.make_api_request('PATCH', update_endpoint, event)
        
        return {
            "success": True,
            "event_id": result.get('id'),
            "title": result.get('summary'),
            "status": result.get('status'),
            "cancellation_type": "soft",
            "cancellation_message": cancellation_message,
            "html_link": result.get('htmlLink')
        }
    
    def validate_cancel_input(self, event_id: str) -> tuple[bool, Optional[str]]:
        """
        Validate cancel input parameters
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not event_id or not event_id.strip():
            return False, "Event ID is required"
        
        # Check if event exists
        try:
            get_endpoint = f"/calendars/{self.calendar_id}/events/{event_id}"
            event = self.auth.make_api_request('GET', get_endpoint)
            
            if event.get('status') == 'cancelled':
                return False, "Event is already cancelled"
                
        except Exception:
            return False, f"Event with ID {event_id} not found"
        
        return True, None
    
    def get_cancellable_events(self, max_results: int = 10) -> Dict[str, Any]:
        """
        Get list of upcoming events that can be cancelled
        
        Args:
            max_results: Maximum number of events to return
            
        Returns:
            Dict containing list of cancellable events
        """
        from datetime import datetime
        from urllib.parse import urlencode
        
        time_min = datetime.utcnow().isoformat() + 'Z'
        params = {
            'maxResults': max_results,
            'timeMin': time_min,
            'singleEvents': True,
            'orderBy': 'startTime'
        }
        
        endpoint = f"/calendars/{self.calendar_id}/events?{urlencode(params)}"
        result = self.auth.make_api_request('GET', endpoint)
        
        events = []
        for event in result.get('items', []):
            if event.get('status') != 'cancelled':
                events.append({
                    "event_id": event.get('id'),
                    "title": event.get('summary'),
                    "start_time": event.get('start', {}).get('dateTime'),
                    "attendees_count": len(event.get('attendees', []))
                })
        
        return {
            "total_events": len(events),
            "events": events
        }