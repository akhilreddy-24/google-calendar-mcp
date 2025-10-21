from typing import Dict, Any, List, Optional
from datetime import datetime
from urllib.parse import urlencode
from auth.google_auth import GoogleAuth
from config.settings import Settings

class ListService:
    """Service for listing calendar events"""
    
    def __init__(self, auth: GoogleAuth):
        self.auth = auth
        self.calendar_id = Settings.DEFAULT_CALENDAR_ID
    
    def list_upcoming_meetings(
        self,
        max_results: int = 10,
        time_min: str = None,
        time_max: str = None
    ) -> Dict[str, Any]:
        """
        List upcoming calendar meetings
        
        Args:
            max_results: Maximum number of events to return
            time_min: Start time filter (ISO format)
            time_max: End time filter (ISO format)
            
        Returns:
            Dict containing list of upcoming meetings
        """
        
        # Default to current time if not specified
        if not time_min:
            time_min = datetime.utcnow().isoformat() + 'Z'
        
        # Build query parameters
        params = {
            'maxResults': max_results,
            'timeMin': time_min,
            'singleEvents': True,
            'orderBy': 'startTime'
        }
        
        if time_max:
            params['timeMax'] = time_max
        
        endpoint = f"/calendars/{self.calendar_id}/events?{urlencode(params)}"
        
        try:
            result = self.auth.make_api_request('GET', endpoint)
            
            events = []
            for event in result.get('items', []):
                # Only include confirmed events (not cancelled)
                if event.get('status') == 'confirmed':
                    event_info = {
                        "event_id": event.get('id'),
                        "title": event.get('summary', 'No title'),
                        "start_time": event.get('start', {}).get('dateTime', event.get('start', {}).get('date', 'Unknown')),
                        "end_time": event.get('end', {}).get('dateTime', event.get('end', {}).get('date', 'Unknown')),
                        "description": event.get('description', ''),
                        "location": event.get('location', ''),
                        "attendees": [att.get('email') for att in event.get('attendees', [])],
                        "meet_link": event.get('hangoutLink', ''),
                        "html_link": event.get('htmlLink', ''),
                        "status": event.get('status')
                    }
                    events.append(event_info)
            
            return {
                "success": True,
                "total_events": len(events),
                "events": events,
                "time_range": {
                    "from": time_min,
                    "to": time_max if time_max else "No limit"
                }
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to list meetings: {str(e)}",
                "events": []
            }
    
    def find_event_by_criteria(
        self,
        title_keywords: List[str] = None,
        date: str = None,
        time: str = None
    ) -> Dict[str, Any]:
        """
        Find events matching specific criteria
        
        Args:
            title_keywords: Keywords to search in title
            date: Date to search (YYYY-MM-DD)
            time: Time to search (HH:MM)
            
        Returns:
            Dict containing matching events
        """
        
        # Get upcoming events
        all_events = self.list_upcoming_meetings(max_results=50)
        
        if not all_events.get('success'):
            return all_events
        
        matching_events = []
        
        for event in all_events.get('events', []):
            match = True
            
            # Check title keywords
            if title_keywords:
                title = event.get('title', '').lower()
                if not any(keyword.lower() in title for keyword in title_keywords):
                    match = False
            
            # Check date
            if date and match:
                event_date = event.get('start_time', '').split('T')[0]
                if event_date != date:
                    match = False
            
            # Check time (approximate match)
            if time and match:
                event_time = event.get('start_time', '').split('T')[1] if 'T' in event.get('start_time', '') else ''
                event_hour = event_time.split(':')[0] if ':' in event_time else ''
                search_hour = time.split(':')[0] if ':' in time else ''
                if event_hour != search_hour:
                    match = False
            
            if match:
                matching_events.append(event)
        
        return {
            "success": True,
            "total_matches": len(matching_events),
            "events": matching_events
        }
    
    def format_events_for_display(self, events: List[Dict]) -> str:
        """Format events list for readable display"""
        if not events:
            return "No upcoming meetings found."
        
        lines = []
        for i, event in enumerate(events, 1):
            start_time = event.get('start_time', '')
            if 'T' in start_time:
                date_part, time_part = start_time.split('T')
                formatted_time = f"{date_part} at {time_part[:5]}"
            else:
                formatted_time = start_time
            
            lines.append(f"{i}. {event.get('title')}")
            lines.append(f"   📅 {formatted_time}")
            lines.append(f"   🆔 ID: {event.get('event_id')}")
            
            if event.get('attendees'):
                lines.append(f"   👥 Attendees: {len(event.get('attendees'))}")
            
            lines.append("")
        
        return "\n".join(lines)