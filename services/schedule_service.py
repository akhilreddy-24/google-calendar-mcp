from typing import Dict, Any, List, Optional
from datetime import datetime
from auth.google_auth import GoogleAuth
from config.settings import Settings

class ScheduleService:
    """Service for scheduling calendar events"""
    
    def __init__(self, auth: GoogleAuth):
        self.auth = auth
        self.calendar_id = Settings.DEFAULT_CALENDAR_ID
        self.timezone = Settings.DEFAULT_TIMEZONE
    
    def schedule_meeting(
        self,
        title: str,
        start_time: str,
        end_time: str,
        description: str = "",
        attendees: Optional[List[str]] = None,
        add_meet_link: bool = True,
        location: str = ""
    ) -> Dict[str, Any]:
        """
        Schedule a new calendar meeting
        
        Args:
            title: Meeting title/summary
            start_time: Start time in ISO format (YYYY-MM-DDTHH:MM:SS)
            end_time: End time in ISO format
            description: Meeting description
            attendees: List of attendee email addresses
            add_meet_link: Whether to add Google Meet link
            location: Physical location
            
        Returns:
            Dict containing event details including event_id and meet_link
        """
        
        # Validate datetime format
        try:
            datetime.fromisoformat(start_time)
            datetime.fromisoformat(end_time)
        except ValueError:
            raise ValueError("Invalid datetime format. Use YYYY-MM-DDTHH:MM:SS")
        
        # Build event data
        event_data = {
            "summary": title,
            "description": description,
            "start": {
                "dateTime": start_time,
                "timeZone": self.timezone
            },
            "end": {
                "dateTime": end_time,
                "timeZone": self.timezone
            }
        }
        
        # Add location if provided
        if location:
            event_data["location"] = location
        
        # Add attendees if provided
        if attendees:
            event_data["attendees"] = [{"email": email} for email in attendees]
            event_data["sendUpdates"] = "all"  # Send email notifications
        
        # Add Google Meet link if requested
        if add_meet_link:
            event_data["conferenceData"] = {
                "createRequest": {
                    "requestId": f"meet-{datetime.now().timestamp()}",
                    "conferenceSolutionKey": {"type": "hangoutsMeet"}
                }
            }
        
        # Make API request
        endpoint = f"/calendars/{self.calendar_id}/events"
        if add_meet_link:
            endpoint += "?conferenceDataVersion=1"
        
        result = self.auth.make_api_request('POST', endpoint, event_data)
        
        # Format response
        return {
            "success": True,
            "event_id": result.get('id'),
            "title": result.get('summary'),
            "start_time": result.get('start', {}).get('dateTime'),
            "end_time": result.get('end', {}).get('dateTime'),
            "meet_link": result.get('hangoutLink', 'No Meet link'),
            "status": result.get('status'),
            "html_link": result.get('htmlLink'),
            "created": result.get('created'),
            "attendees": [att.get('email') for att in result.get('attendees', [])]
        }
    
    def validate_schedule_input(
        self,
        title: str,
        start_time: str,
        end_time: str
    ) -> tuple[bool, Optional[str]]:
        """
        Validate schedule input parameters
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not title or not title.strip():
            return False, "Title is required"
        
        if not start_time or not end_time:
            return False, "Start time and end time are required"
        
        try:
            start_dt = datetime.fromisoformat(start_time)
            end_dt = datetime.fromisoformat(end_time)
            
            if end_dt <= start_dt:
                return False, "End time must be after start time"
            
            if start_dt < datetime.now():
                return False, "Cannot schedule meetings in the past"
                
        except ValueError as e:
            return False, f"Invalid datetime format: {str(e)}"
        
        return True, None