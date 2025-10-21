from typing import Dict, Any, Optional
from datetime import datetime
from auth.google_auth import GoogleAuth
from config.settings import Settings

class RescheduleService:
    """Service for rescheduling calendar events"""
    
    def __init__(self, auth: GoogleAuth):
        self.auth = auth
        self.calendar_id = Settings.DEFAULT_CALENDAR_ID
        self.timezone = Settings.DEFAULT_TIMEZONE
    
    def reschedule_meeting(
        self,
        event_id: str,
        new_start_time: str,
        new_end_time: str,
        notify_attendees: bool = True
    ) -> Dict[str, Any]:
        """
        Reschedule an existing calendar meeting
        
        Args:
            event_id: Google Calendar event ID
            new_start_time: New start time in ISO format (YYYY-MM-DDTHH:MM:SS)
            new_end_time: New end time in ISO format
            notify_attendees: Whether to send update notifications to attendees
            
        Returns:
            Dict containing updated event details
        """
        
        # Validate datetime format
        try:
            datetime.fromisoformat(new_start_time)
            datetime.fromisoformat(new_end_time)
        except ValueError:
            raise ValueError("Invalid datetime format. Use YYYY-MM-DDTHH:MM:SS")
        
        # First, get the existing event
        get_endpoint = f"/calendars/{self.calendar_id}/events/{event_id}"
        existing_event = self.auth.make_api_request('GET', get_endpoint)
        
        if not existing_event:
            raise ValueError(f"Event with ID {event_id} not found")
        
        # Update the event times
        existing_event['start'] = {
            "dateTime": new_start_time,
            "timeZone": self.timezone
        }
        existing_event['end'] = {
            "dateTime": new_end_time,
            "timeZone": self.timezone
        }
        
        # Make update request
        update_endpoint = f"/calendars/{self.calendar_id}/events/{event_id}"
        if notify_attendees:
            update_endpoint += "?sendUpdates=all"
        
        result = self.auth.make_api_request('PUT', update_endpoint, existing_event)
        
        # Format response
        old_start = existing_event.get('start', {}).get('dateTime', 'Unknown')
        
        return {
            "success": True,
            "event_id": result.get('id'),
            "title": result.get('summary'),
            "old_start_time": old_start,
            "new_start_time": result.get('start', {}).get('dateTime'),
            "new_end_time": result.get('end', {}).get('dateTime'),
            "status": result.get('status'),
            "updated": result.get('updated'),
            "html_link": result.get('htmlLink'),
            "attendees_notified": notify_attendees,
            "meet_link": result.get('hangoutLink', 'No Meet link')
        }
    
    def get_event_details(self, event_id: str) -> Dict[str, Any]:
        """
        Get details of an event (useful before rescheduling)
        
        Args:
            event_id: Google Calendar event ID
            
        Returns:
            Dict containing event details
        """
        endpoint = f"/calendars/{self.calendar_id}/events/{event_id}"
        event = self.auth.make_api_request('GET', endpoint)
        
        return {
            "event_id": event.get('id'),
            "title": event.get('summary'),
            "description": event.get('description', ''),
            "start_time": event.get('start', {}).get('dateTime'),
            "end_time": event.get('end', {}).get('dateTime'),
            "status": event.get('status'),
            "location": event.get('location', ''),
            "meet_link": event.get('hangoutLink', ''),
            "attendees": [att.get('email') for att in event.get('attendees', [])],
            "created": event.get('created'),
            "updated": event.get('updated')
        }
    
    def validate_reschedule_input(
        self,
        event_id: str,
        new_start_time: str,
        new_end_time: str
    ) -> tuple[bool, Optional[str]]:
        """
        Validate reschedule input parameters
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not event_id or not event_id.strip():
            return False, "Event ID is required"
        
        if not new_start_time or not new_end_time:
            return False, "New start time and end time are required"
        
        try:
            start_dt = datetime.fromisoformat(new_start_time)
            end_dt = datetime.fromisoformat(new_end_time)
            
            if end_dt <= start_dt:
                return False, "End time must be after start time"
            
            if start_dt < datetime.now():
                return False, "Cannot reschedule to a time in the past"
                
        except ValueError as e:
            return False, f"Invalid datetime format: {str(e)}"
        
        return True, None