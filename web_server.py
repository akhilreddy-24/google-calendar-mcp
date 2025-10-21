#!/usr/bin/env python3
"""
Web API Server for Google Calendar MCP
Exposes the MCP server functionality via REST API
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import asyncio
from datetime import datetime
import os
from openai import OpenAI
import json

# Import services
from auth.google_auth import GoogleAuth
from services.schedule_service import ScheduleService
from services.reschedule_service import RescheduleService
from services.cancel_service import CancelService
from services.list_service import ListService
from services.batch_service import BatchService

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*", "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"]}})

# Initialize services
auth = GoogleAuth()
schedule_service = ScheduleService(auth)
reschedule_service = RescheduleService(auth)
cancel_service = CancelService(auth)
list_service = ListService(auth)
batch_service = BatchService(auth)

# Initialize OpenAI
openai_client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# Add OPTIONS handler for all routes
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

@app.route('/')
def home():
    """API home page"""
    return jsonify({
        "status": "running",
        "service": "Google Calendar MCP API",
        "version": "1.0.0",
        "endpoints": {
            "GET /health": "Health check",
            "GET /meetings": "List upcoming meetings",
            "POST /meetings": "Schedule a new meeting",
            "PUT /meetings/<event_id>": "Reschedule a meeting",
            "DELETE /meetings/<event_id>": "Cancel a meeting"
        }
    })

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat()
    })

@app.route('/meetings', methods=['GET'])
def list_meetings():
    """List upcoming meetings"""
    try:
        max_results = request.args.get('max_results', 10, type=int)
        result = list_service.list_upcoming_meetings(max_results=max_results)
        return jsonify(result), 200 if result.get('success') else 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/meetings', methods=['POST'])
def schedule_meeting():
    """Schedule a new meeting"""
    try:
        data = request.json
        
        # Validate required fields
        required = ['title', 'start_time', 'end_time']
        missing = [f for f in required if f not in data]
        if missing:
            return jsonify({
                "success": False,
                "error": f"Missing required fields: {', '.join(missing)}"
            }), 400
        
        # Schedule the meeting
        result = schedule_service.schedule_meeting(
            title=data.get('title'),
            start_time=data.get('start_time'),
            end_time=data.get('end_time'),
            description=data.get('description', ''),
            attendees=data.get('attendees', []),
            add_meet_link=data.get('add_meet_link', True),
            location=data.get('location', '')
        )
        
        return jsonify(result), 201 if result.get('success') else 400
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/meetings/<event_id>', methods=['PUT'])
def reschedule_meeting(event_id):
    """Reschedule a meeting"""
    try:
        data = request.json
        
        # Validate required fields
        required = ['new_start_time', 'new_end_time']
        missing = [f for f in required if f not in data]
        if missing:
            return jsonify({
                "success": False,
                "error": f"Missing required fields: {', '.join(missing)}"
            }), 400
        
        # Reschedule the meeting
        result = reschedule_service.reschedule_meeting(
            event_id=event_id,
            new_start_time=data.get('new_start_time'),
            new_end_time=data.get('new_end_time'),
            notify_attendees=data.get('notify_attendees', True)
        )
        
        return jsonify(result), 200 if result.get('success') else 400
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/meetings/<event_id>', methods=['DELETE'])
def cancel_meeting(event_id):
    """Cancel a meeting"""
    try:
        data = request.json or {}
        
        # Cancel the meeting
        result = cancel_service.cancel_meeting(
            event_id=event_id,
            notify_attendees=data.get('notify_attendees', True),
            cancellation_message=data.get('cancellation_message', '')
        )
        
        return jsonify(result), 200 if result.get('success') else 400
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/meetings/batch/schedule', methods=['POST'])
def batch_schedule():
    """Batch schedule multiple meetings"""
    try:
        data = request.json
        meetings = data.get('meetings', [])
        
        if not meetings:
            return jsonify({
                "success": False,
                "error": "No meetings provided"
            }), 400
        
        results = []
        successful = 0
        failed = 0
        
        for meeting in meetings:
            try:
                result = schedule_service.schedule_meeting(
                    title=meeting.get('title'),
                    start_time=meeting.get('start_time'),
                    end_time=meeting.get('end_time'),
                    description=meeting.get('description', ''),
                    attendees=meeting.get('attendees', []),
                    add_meet_link=meeting.get('add_meet_link', True),
                    location=meeting.get('location', '')
                )
                results.append(result)
                if result.get('success'):
                    successful += 1
                else:
                    failed += 1
            except Exception as e:
                results.append({"success": False, "error": str(e)})
                failed += 1
        
        return jsonify({
            "success": True,
            "total": len(meetings),
            "successful": successful,
            "failed": failed,
            "results": results
        }), 200
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    """
    Natural language chat endpoint
    Uses OpenAI to understand user intent and execute calendar operations
    """
    try:
        data = request.json
        user_message = data.get('message', '').strip()
        conversation_history = data.get('history', [])
        
        if not user_message:
            return jsonify({
                "success": False,
                "error": "Message is required"
            }), 400
        
        # Get recent meetings for context (only 5)
        meetings_result = list_service.list_upcoming_meetings(max_results=5)
        meetings_context = ""
        
        if meetings_result.get('success') and meetings_result.get('events'):
            meetings_context = "\n\nAvailable meetings:\n"
            for i, meeting in enumerate(meetings_result['events'], 1):
                start = meeting.get('start_time', '')
                end = meeting.get('end_time', '')
                
                # Calculate duration
                duration = "unknown"
                try:
                    if start and end:
                        from datetime import datetime
                        start_dt = datetime.fromisoformat(start.replace('Z', '+00:00').split('+')[0])
                        end_dt = datetime.fromisoformat(end.replace('Z', '+00:00').split('+')[0])
                        duration_minutes = int((end_dt - start_dt).total_seconds() / 60)
                        duration = f"{duration_minutes} minutes"
                except:
                    pass
                
                meetings_context += f"{i}. {meeting.get('title')} - {start} - Duration: {duration} (ID: {meeting.get('event_id')})\n"
        
        # Build conversation context
        conversation = "\n".join([
            f"{'User' if msg['role'] == 'user' else 'Assistant'}: {msg['content']}"
            for msg in conversation_history[-6:]
        ])
        
        # Use OpenAI to understand and respond conversationally
        system_prompt = f"""You are a helpful calendar assistant. Your job is to help users manage their calendar meetings through natural conversation.

BATCH OPERATIONS - IMPORTANT:
- If user mentions MULTIPLE meetings (e.g., "schedule 2 meetings", "schedule A and B"), use action "batch_schedule" with "meetings" array
- For batch reschedule, use "batch_reschedule" with "reschedules" array
- For batch cancel, use "batch_cancel" with "cancellations" array

IMPORTANT: If the user's request is VAGUE or MISSING DETAILS, you MUST ask for clarification. DO NOT assume or make up details.

When user wants to reschedule:
- If duration is NOT mentioned, ALWAYS ask: "Would you like to keep the same meeting duration or change it?"
- Only proceed with reschedule if user confirms duration
- Calculate end_time based on: new_start_time + duration
1. Meeting title/subject
2. Date (today, tomorrow, specific date)
3. Time (e.g., 2pm, 14:00)
4. Duration (default 1 hour if not specified)
5. Attendees (optional)

If ANY of these are missing, ask the user for them in a friendly way.

Current context:
- Current date/time: {datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")}
- User's timezone: Asia/Kolkata
{meetings_context}

Previous conversation:
{conversation}

Current user message: "{user_message}"

Analyze if you have enough information to take action. If not, ask for missing details.

Return JSON in this format:
{{
  "needs_clarification": true/false,
  "clarification_message": "Your friendly question to user (if needs_clarification is true)",
  "action": "list|schedule|batch_schedule|reschedule|batch_reschedule|cancel|batch_cancel|null",
  "event_id": "event ID (for reschedule/cancel) - MUST be from available meetings list",
  "title": "meeting title (for schedule)",
  "start_time": "ISO format YYYY-MM-DDTHH:MM:SS - MUST be complete datetime string",
  "end_time": "ISO format YYYY-MM-DDTHH:MM:SS - MUST be complete datetime string",
  "description": "optional",
  "attendees": ["email1", "email2"],
  "cancellation_message": "reason (for cancel)",
  "meetings": [
    {{"title": "...", "start_time": "YYYY-MM-DDTHH:MM:SS", "end_time": "YYYY-MM-DDTHH:MM:SS", "attendees": []}}
  ],
  "reschedules": [
    {{"event_id": "...", "new_start_time": "YYYY-MM-DDTHH:MM:SS", "new_end_time": "YYYY-MM-DDTHH:MM:SS"}}
  ],
  "cancellations": [
    {{"event_id": "...", "cancellation_message": "..."}}
  ]
}}

CRITICAL DATETIME RULES:
- Format: YYYY-MM-DDTHH:MM:SS (example: 2025-10-20T11:00:00)
- DO NOT add timezone (+05:30 or Z) - just the datetime
- "11 am" = 11:00:00 (not 11:00)
- "5 pm" = 17:00:00
- "3:15 pm" = 15:15:00
- Today: {datetime.now().strftime("%Y-%m-%d")}
- Tomorrow: {(datetime.now() + __import__('datetime').timedelta(days=1)).strftime("%Y-%m-%d")}
- "same day" = use the date from the original meeting in available meetings

Examples:
- User: "Schedule a meeting tomorrow" → needs_clarification: true, ask for: time, title
- User: "Schedule team standup tomorrow at 10am" → needs_clarification: false, action: schedule
- User: "Schedule 2 meetings: QA at 3pm and Product at 5pm tomorrow" → action: batch_schedule, meetings: [...]
- User: "Reschedule first meeting to 11am" → needs_clarification: true, ask: "Would you like to keep the same meeting duration or change it?"
- User: "Reschedule to 11am, keep same duration" → needs_clarification: false, action: reschedule (look at available meetings, find original duration, calculate: if original was 30min and new start is 11:00:00, then end_time = 11:30:00)
- User: "Reschedule to 11am for 45 minutes" → needs_clarification: false, action: reschedule (end_time = 11:45am)

Return ONLY valid JSON."""

        response = openai_client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            response_format={"type": "json_object"}
        )
        
        parsed = response.choices[0].message.content
        intent = json.loads(parsed)
        
        # Debug logging
        print(f"DEBUG - User message: {user_message}", flush=True)
        print(f"DEBUG - Parsed intent: {json.dumps(intent, indent=2)}", flush=True)
        
        # Check if we need clarification
        if intent.get('needs_clarification'):
            return jsonify({
                "success": True,
                "needs_clarification": True,
                "message": intent.get('clarification_message'),
                "action": None
            })
        
        # Execute the action
        action = intent.get('action')
        
        if action == 'list':
            result = list_service.list_upcoming_meetings(max_results=5)
            return jsonify({
                "success": True,
                "action": "list",
                "result": result,
                "message": format_meetings_list(result)
            })
        
        elif action == 'schedule':
            result = schedule_service.schedule_meeting(
                title=intent.get('title'),
                start_time=intent.get('start_time'),
                end_time=intent.get('end_time'),
                description=intent.get('description', ''),
                attendees=intent.get('attendees', []),
                add_meet_link=True
            )
            return jsonify({
                "success": True,
                "action": "schedule",
                "result": result,
                "message": format_schedule_response(result)
            })
        
        elif action == 'batch_schedule':
            meetings = intent.get('meetings', [])
            if not meetings:
                return jsonify({"success": False, "message": "No meetings to schedule"})
            
            result = batch_service.batch_schedule_meetings(meetings)
            return jsonify({
                "success": True,
                "action": "batch_schedule",
                "result": result,
                "message": format_batch_schedule_response(result)
            })
        
        elif action == 'reschedule':
            # Validate that we have the required fields
            if not intent.get('event_id'):
                return jsonify({
                    "success": False,
                    "message": "Could not identify which meeting to reschedule. Please specify the meeting."
                })
            
            start_time_raw = intent.get('start_time') or intent.get('new_start_time')
            end_time_raw = intent.get('end_time') or intent.get('new_end_time')
            
            if not start_time_raw or not end_time_raw:
                return jsonify({
                    "success": False,
                    "message": "Missing new start time or end time for rescheduling."
                })
            
            # Ensure they are strings and remove timezone if present
            start_time = str(start_time_raw).split('+')[0].split('Z')[0]  # Remove +05:30 or Z
            end_time = str(end_time_raw).split('+')[0].split('Z')[0]
            
            print(f"DEBUG - Reschedule: event_id={intent.get('event_id')}, start={start_time}, end={end_time}", flush=True)
            
            result = reschedule_service.reschedule_meeting(
                event_id=intent.get('event_id'),
                new_start_time=start_time,
                new_end_time=end_time
            )
            return jsonify({
                "success": True,
                "action": "reschedule",
                "result": result,
                "message": format_reschedule_response(result)
            })
        
        elif action == 'batch_reschedule':
            reschedules = intent.get('reschedules', [])
            if not reschedules:
                return jsonify({"success": False, "message": "No meetings to reschedule"})
            
            result = batch_service.batch_reschedule_meetings(reschedules)
            return jsonify({
                "success": True,
                "action": "batch_reschedule",
                "result": result,
                "message": format_batch_reschedule_response(result)
            })
        
        elif action == 'cancel':
            result = cancel_service.cancel_meeting(
                event_id=intent.get('event_id'),
                cancellation_message=intent.get('cancellation_message', '')
            )
            return jsonify({
                "success": True,
                "action": "cancel",
                "result": result,
                "message": format_cancel_response(result)
            })
        
        elif action == 'batch_cancel':
            cancellations = intent.get('cancellations', [])
            if not cancellations:
                return jsonify({"success": False, "message": "No meetings to cancel"})
            
            result = batch_service.batch_cancel_meetings(cancellations)
            return jsonify({
                "success": True,
                "action": "batch_cancel",
                "result": result,
                "message": format_batch_cancel_response(result)
            })
        
        else:
            return jsonify({
                "success": True,
                "message": "I'm here to help with your calendar. You can:\n\n📅 Show my meetings\n➕ Schedule a meeting\n🔄 Reschedule a meeting\n❌ Cancel a meeting\n\nWhat would you like to do?"
            })
        
    except Exception as e:
        import traceback
        print(f"Error in chat endpoint: {traceback.format_exc()}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

def format_meetings_list(result):
    """Format meetings list for display"""
    if not result.get('success') or not result.get('events'):
        return "📭 You have no upcoming meetings."
    
    events = result['events']
    message = f"📅 Your next {len(events)} meetings:\n\n"
    
    for i, meeting in enumerate(events, 1):
        start_time = meeting.get('start_time')
        formatted_date = format_date_human(start_time)
        
        message += f"{i}. 📌 {meeting.get('title')}\n"
        message += f"   📅 {formatted_date}\n"
        message += f"   🆔 {meeting.get('event_id')}\n"
        if meeting.get('meet_link'):
            message += f"   🔗 {meeting.get('meet_link')}\n"
        message += "\n"
    
    return message

def format_date_human(iso_datetime):
    """Convert ISO datetime to human-readable format"""
    try:
        if not iso_datetime:
            return "No date"
        
        if 'T' in iso_datetime:
            dt = datetime.fromisoformat(iso_datetime.replace('Z', '+00:00'))
        else:
            dt = datetime.fromisoformat(iso_datetime)
        
        return dt.strftime("%B %d, %Y at %-I:%M %p")
    except:
        return iso_datetime

def format_schedule_response(result):
    """Format schedule response"""
    if not result.get('success'):
        return f"❌ Failed to schedule: {result.get('error')}"
    
    formatted_date = format_date_human(result.get('start_time'))
    
    return f"""✅ Meeting scheduled successfully!

📌 {result.get('title')}
🕒 {formatted_date}
🆔 {result.get('event_id')}
🔗 {result.get('meet_link', 'No Meet link')}"""

def format_batch_schedule_response(result):
    """Format batch schedule response"""
    successful = result.get('successful', 0)
    failed = result.get('failed', 0)
    total = result.get('total_meetings', 0)
    
    message = f"✅ Batch Schedule Complete!\n\n"
    message += f"📊 Summary:\n"
    message += f"   Total: {total} meetings\n"
    message += f"   ✅ Successful: {successful}\n"
    message += f"   ❌ Failed: {failed}\n\n"
    
    for i, item in enumerate(result.get('results', []), 1):
        if item.get('status') == 'success':
            meeting = item.get('result', {})
            formatted_date = format_date_human(meeting.get('start_time'))
            message += f"{i}. ✅ {meeting.get('title')}\n"
            message += f"   📅 {formatted_date}\n"
            message += f"   🔗 {meeting.get('meet_link', 'No Meet link')}\n"
        else:
            message += f"{i}. ❌ Failed: {item.get('error')}\n"
        message += "\n"
    
    return message

def format_reschedule_response(result):
    """Format reschedule response"""
    if not result.get('success'):
        return f"❌ Failed to reschedule: {result.get('error')}"
    
    formatted_date = format_date_human(result.get('new_start_time'))
    
    return f"""✅ Meeting rescheduled successfully!

📌 {result.get('title')}
🕒 New time: {formatted_date}
✉️ Attendees notified: {result.get('attendees_notified')}"""

def format_batch_reschedule_response(result):
    """Format batch reschedule response"""
    successful = result.get('successful', 0)
    failed = result.get('failed', 0)
    total = result.get('total_meetings', 0)
    
    message = f"✅ Batch Reschedule Complete!\n\n"
    message += f"📊 Summary:\n"
    message += f"   Total: {total} meetings\n"
    message += f"   ✅ Successful: {successful}\n"
    message += f"   ❌ Failed: {failed}\n\n"
    
    for i, item in enumerate(result.get('results', []), 1):
        if item.get('status') == 'success':
            meeting = item.get('result', {})
            formatted_date = format_date_human(meeting.get('new_start_time'))
            message += f"{i}. ✅ {meeting.get('title')}\n"
            message += f"   🕒 New time: {formatted_date}\n"
        else:
            message += f"{i}. ❌ Failed: {item.get('error')}\n"
        message += "\n"
    
    return message

def format_cancel_response(result):
    """Format cancel response"""
    if not result.get('success'):
        return f"❌ Failed to cancel: {result.get('error')}"
    
    return f"""✅ Meeting cancelled successfully!

📌 {result.get('title')}
❌ Status: {result.get('status')}
✉️ Attendees notified: {result.get('attendees_notified')}"""

def format_batch_cancel_response(result):
    """Format batch cancel response"""
    successful = result.get('successful', 0)
    failed = result.get('failed', 0)
    total = result.get('total_meetings', 0)
    
    message = f"✅ Batch Cancel Complete!\n\n"
    message += f"📊 Summary:\n"
    message += f"   Total: {total} meetings\n"
    message += f"   ✅ Cancelled: {successful}\n"
    message += f"   ❌ Failed: {failed}\n\n"
    
    for i, item in enumerate(result.get('results', []), 1):
        if item.get('status') == 'success':
            meeting = item.get('result', {})
            message += f"{i}. ✅ {meeting.get('title')} - Cancelled\n"
        else:
            message += f"{i}. ❌ Failed: {item.get('error')}\n"
        message += "\n"
    
    return message

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        "success": False,
        "error": "Endpoint not found"
    }), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        "success": False,
        "error": "Internal server error"
    }), 500

if __name__ == '__main__':
    print("="*60)
    print("🌐 Google Calendar API Server Starting...")
    print("="*60)
    print("\n📋 Available Endpoints:")
    print("  GET  /                      - API info")
    print("  GET  /health                - Health check")
    print("  GET  /meetings              - List meetings")
    print("  POST /meetings              - Schedule meeting")
    print("  PUT  /meetings/<event_id>   - Reschedule meeting")
    print("  DELETE /meetings/<event_id> - Cancel meeting")
    print("  POST /meetings/batch/schedule - Batch schedule")
    print("  POST /chat                  - Natural language chat")
    print("\n🚀 Server running on http://localhost:5000")
    print("="*60 + "\n")
    
    app.run(host='0.0.0.0', port=5000, debug=False)