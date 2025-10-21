#!/usr/bin/env python3
"""
Natural Language Calendar Scheduler using OpenAI
User speaks naturally, OpenAI extracts details and calls MCP tools
"""

import os
import json
import subprocess
from datetime import datetime
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class NaturalLanguageScheduler:
    """Uses OpenAI to parse natural language and schedule meetings"""
    
    def __init__(self):
        self.openai_client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        self.mcp_process = None
        self.message_id = 0
        self.conversation_history = []
        self.last_event_id = None
        self.last_meeting_list = []
        self.start_mcp_server()
        
    def start_mcp_server(self):
        """Start the MCP server"""
        print("🚀 Starting MCP Server...", end=" ")
        self.mcp_process = subprocess.Popen(
            ['python3', 'server.py'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        
        # Initialize
        self.send_mcp_message("initialize", {
            "protocolVersion": "2024-11-05",
            "clientInfo": {"name": "nl-scheduler", "version": "1.0.0"}
        })
        print("✅ Ready!\n")
    
    def send_mcp_message(self, method: str, params: dict) -> dict:
        """Send message to MCP server"""
        self.message_id += 1
        message = {
            "jsonrpc": "2.0",
            "id": self.message_id,
            "method": method,
            "params": params
        }
        
        self.mcp_process.stdin.write(json.dumps(message) + "\n")
        self.mcp_process.stdin.flush()
        
        response_line = self.mcp_process.stdout.readline()
        return json.loads(response_line)
    
    def call_mcp_tool(self, tool_name: str, arguments: dict) -> dict:
        """Call an MCP tool"""
        response = self.send_mcp_message("tools/call", {
            "name": tool_name,
            "arguments": arguments
        })
        return json.loads(response['result']['content'][0]['text'])
    
    def process_natural_language(self, user_input: str) -> str:
        """Process natural language using OpenAI and execute calendar operations"""
        
        print(f"\n💬 You: {user_input}\n")
        
        # Add to conversation history
        self.conversation_history.append({
            "role": "user",
            "content": user_input
        })
        
        # Get current context
        current_date = datetime.now().strftime("%A, %B %d, %Y %I:%M %p")
        
        # Define tools for OpenAI function calling
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "list_meetings",
                    "description": "List upcoming calendar meetings. ALWAYS call this first when user wants to reschedule or cancel a meeting to see what meetings exist.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "max_results": {
                                "type": "integer",
                                "description": "Number of meetings to list (default 5)",
                                "default": 5
                            }
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "batch_schedule_meetings",
                    "description": "Schedule MULTIPLE meetings at once when user requests scheduling more than one meeting",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "meetings": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "title": {"type": "string"},
                                        "start_time": {"type": "string"},
                                        "end_time": {"type": "string"},
                                        "description": {"type": "string"},
                                        "attendees": {"type": "array", "items": {"type": "string"}},
                                        "add_meet_link": {"type": "boolean"}
                                    },
                                    "required": ["title", "start_time", "end_time"]
                                }
                            }
                        },
                        "required": ["meetings"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "batch_reschedule_meetings",
                    "description": "Reschedule MULTIPLE meetings at once",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "reschedules": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "event_id": {"type": "string"},
                                        "new_start_time": {"type": "string"},
                                        "new_end_time": {"type": "string"}
                                    },
                                    "required": ["event_id", "new_start_time", "new_end_time"]
                                }
                            }
                        },
                        "required": ["reschedules"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "batch_cancel_meetings",
                    "description": "Cancel MULTIPLE meetings at once",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "cancellations": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "event_id": {"type": "string"},
                                        "cancellation_message": {"type": "string"}
                                    },
                                    "required": ["event_id"]
                                }
                            }
                        },
                        "required": ["cancellations"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "schedule_meeting",
                    "description": "Schedule a new calendar meeting. Extract all details from natural language.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "title": {
                                "type": "string",
                                "description": "Meeting title/subject"
                            },
                            "start_time": {
                                "type": "string",
                                "description": "Start time in ISO format YYYY-MM-DDTHH:MM:SS"
                            },
                            "end_time": {
                                "type": "string",
                                "description": "End time in ISO format YYYY-MM-DDTHH:MM:SS"
                            },
                            "description": {
                                "type": "string",
                                "description": "Meeting description or agenda"
                            },
                            "attendees": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of attendee email addresses"
                            },
                            "add_meet_link": {
                                "type": "boolean",
                                "description": "Whether to add Google Meet link"
                            }
                        },
                        "required": ["title", "start_time", "end_time"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "reschedule_meeting",
                    "description": "Reschedule an existing meeting to a new time",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "event_id": {
                                "type": "string",
                                "description": "Event ID of the meeting to reschedule"
                            },
                            "new_start_time": {
                                "type": "string",
                                "description": "New start time in ISO format"
                            },
                            "new_end_time": {
                                "type": "string",
                                "description": "New end time in ISO format"
                            }
                        },
                        "required": ["event_id", "new_start_time", "new_end_time"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "cancel_meeting",
                    "description": "Cancel/delete a meeting",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "event_id": {
                                "type": "string",
                                "description": "Event ID to cancel"
                            },
                            "cancellation_message": {
                                "type": "string",
                                "description": "Reason for cancellation"
                            }
                        },
                        "required": ["event_id"]
                    }
                }
            }
        ]
        
        # System message with context
        system_message = f"""You are a calendar scheduling assistant. Current date and time: {current_date}

CRITICAL INSTRUCTION - READ CAREFULLY:
When a user asks you to perform MULTIPLE DIFFERENT operations in ONE sentence, you MUST call ALL the necessary functions in the SAME response.

Examples of what requires MULTIPLE function calls:
1. "Reschedule meeting A and cancel meeting B" → Call reschedule_meeting() AND cancel_meeting()
2. "Cancel meetings 1 and 2, then schedule a new one" → Call cancel_meeting() twice AND schedule_meeting() once
3. "Schedule a meeting at 2pm and reschedule the 3pm to 4pm" → Call schedule_meeting() AND reschedule_meeting()
4. "Cancel team standup and reschedule 1-on-1 to tomorrow" → Call cancel_meeting() AND reschedule_meeting()

YOU MUST MAKE PARALLEL TOOL CALLS - call multiple functions in the same response, not one at a time!

BATCH vs INDIVIDUAL operations:
- BATCH: Same operation on multiple items
  * "Cancel meetings 1, 2, and 3" → batch_cancel_meetings with 3 event_ids
  * "Schedule 3 meetings for tomorrow" → batch_schedule_meetings
- INDIVIDUAL: Different operations mixed together
  * "Reschedule X and cancel Y" → reschedule_meeting() AND cancel_meeting() (2 separate calls)
  * "Cancel A and schedule B" → cancel_meeting() AND schedule_meeting() (2 separate calls)

WORKFLOW:
1. When user mentions specific meetings by name/time without event_ids:
   - FIRST call list_meetings() 
   - Then make the other function calls based on the event_ids from the list
2. Parse user's request to identify ALL operations needed
3. Call ALL necessary functions in ONE response (parallel calls)

Rules:
- Convert times to ISO format: YYYY-MM-DDTHH:MM:SS
- Default duration: 1 hour
- Today is {datetime.now().strftime("%Y-%m-%d")}
- Always add Google Meet unless told not to

DO NOT ask for clarification if you can identify the meetings from the list. Just execute all operations."""
        
        # Call OpenAI
        messages = [
            {"role": "system", "content": system_message}
        ] + self.conversation_history
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=messages,
                tools=tools,
                tool_choice="auto"
            )
            
            message = response.choices[0].message
            
            # Check if AI wants to call a function
            if message.tool_calls:
                # Check if it's just a list_meetings call (informational)
                is_only_listing = (
                    len(message.tool_calls) == 1 and 
                    message.tool_calls[0].function.name == "list_meetings"
                )
                
                if is_only_listing:
                    # Just listing meetings - execute without confirmation
                    print("🔍 Fetching your meetings...\n")
                    tool_call = message.tool_calls[0]
                    function_name = tool_call.function.name
                    arguments = json.loads(tool_call.function.arguments)
                    
                    result = self.call_mcp_tool(function_name, arguments)
                    response_text = self.format_response(function_name, result)
                    
                    # Add to history
                    self.conversation_history.append({
                        "role": "assistant",
                        "content": response_text
                    })
                    
                    # Store the meeting list for context
                    self.last_meeting_list = result.get('events', [])
                    
                    return response_text
                
                # Multiple operations or non-list operations
                print(f"🤖 AI is calling {len(message.tool_calls)} tool(s)...\n")
                
                all_results = []
                
                for idx, tool_call in enumerate(message.tool_calls, 1):
                    function_name = tool_call.function.name
                    arguments = json.loads(tool_call.function.arguments)
                    
                    # Show what AI understood
                    print(f"📋 Operation {idx}/{len(message.tool_calls)}:")
                    print(f"   Action: {function_name}")
                    for key, value in arguments.items():
                        if key == "attendees" and isinstance(value, list):
                            print(f"   {key}: {', '.join(value)}")
                        elif isinstance(value, list):
                            print(f"   {key}: {len(value)} items")
                        else:
                            print(f"   {key}: {value}")
                    print()
                
                # Ask for confirmation once for all operations
                if len(message.tool_calls) > 1:
                    confirm = input(f"✅ Proceed with all {len(message.tool_calls)} operations? (Y/n): ").strip().lower()
                else:
                    confirm = input("✅ Proceed? (Y/n): ").strip().lower()
                    
                if confirm == 'n':
                    return "❌ All operations cancelled by user"
                
                print("\n⏳ Processing all operations...\n")
                
                # Execute all tool calls
                for idx, tool_call in enumerate(message.tool_calls, 1):
                    function_name = tool_call.function.name
                    arguments = json.loads(tool_call.function.arguments)
                    
                    try:
                        print(f"   [{idx}/{len(message.tool_calls)}] Executing {function_name}...")
                        
                        # Call the MCP tool
                        result = self.call_mcp_tool(function_name, arguments)
                        
                        # Save event ID if scheduling
                        if function_name == "schedule_meeting" and result.get('success'):
                            self.last_event_id = result.get('event_id')
                            with open('last_event_id.txt', 'w') as f:
                                f.write(self.last_event_id)
                        
                        all_results.append({
                            'function': function_name,
                            'result': result,
                            'status': 'success' if result.get('success') else 'failed'
                        })
                        
                        print(f"   ✅ Done\n")
                        
                    except Exception as e:
                        print(f"   ❌ Failed: {str(e)}\n")
                        all_results.append({
                            'function': function_name,
                            'result': {'success': False, 'error': str(e)},
                            'status': 'failed'
                        })
                
                # Format combined response
                response_text = self.format_multi_response(all_results)
                
                # Add assistant response to history
                self.conversation_history.append({
                    "role": "assistant",
                    "content": response_text
                })
                
                return response_text
            else:
                # AI responded with text (asking for clarification, etc.)
                response_text = message.content
                self.conversation_history.append({
                    "role": "assistant",
                    "content": response_text
                })
                return response_text
                
        except Exception as e:
            return f"❌ Error: {str(e)}"
    
    def format_multi_response(self, all_results: list) -> str:
        """Format response for multiple operations"""
        successful = sum(1 for r in all_results if r['status'] == 'success')
        failed = sum(1 for r in all_results if r['status'] == 'failed')
        
        response = [
            f"✅ Completed {len(all_results)} operation(s)",
            f"   ✅ Successful: {successful}",
            f"   ❌ Failed: {failed}",
            ""
        ]
        
        for idx, item in enumerate(all_results, 1):
            function_name = item['function']
            result = item['result']
            
            response.append(f"{'='*60}")
            response.append(f"Operation {idx}: {function_name}")
            response.append(f"{'='*60}")
            response.append(self.format_response(function_name, result))
            response.append("")
        
        return "\n".join(response)
    
    def format_response(self, function_name: str, result: dict) -> str:
        """Format the response for display"""
        if not result.get('success'):
            error_msg = result.get('error', 'Unknown error')
            
            # Provide helpful messages for common errors
            if 'already been deleted' in error_msg or 'already cancelled' in error_msg:
                return f"ℹ️  This meeting has already been cancelled/deleted.\n\nEvent ID: {result.get('event_id')}"
            elif 'not found' in error_msg.lower():
                return f"❌ Meeting not found. The event may have been deleted or the ID is incorrect.\n\nEvent ID: {result.get('event_id')}\n\n💡 Tip: Try scheduling a new meeting first!"
            else:
                return f"❌ Error: {error_msg}"
        
        if function_name == "list_meetings":
            events = result.get('events', [])
            if not events:
                return "📅 You have no upcoming meetings."
            
            response = [
                f"📅 Your upcoming meetings ({result.get('total_events')} total):",
                ""
            ]
            
            for i, event in enumerate(events, 1):
                start_time = event.get('start_time', '')
                if 'T' in start_time:
                    date_part, time_part = start_time.split('T')
                    time_formatted = time_part[:5]  # HH:MM
                    response.append(f"{i}. 📌 {event.get('title')}")
                    response.append(f"   📅 {date_part} at {time_formatted}")
                else:
                    response.append(f"{i}. 📌 {event.get('title')}")
                    response.append(f"   📅 {start_time}")
                
                response.append(f"   🆔 ID: {event.get('event_id')}")
                
                if event.get('attendees'):
                    response.append(f"   👥 {len(event.get('attendees'))} attendees")
                
                if event.get('meet_link'):
                    response.append(f"   🔗 {event.get('meet_link')}")
                
                response.append("")
            
            response.append("💡 To cancel/reschedule, tell me which number or provide the event ID")
            
            return "\n".join(response)
        
        elif function_name == "batch_schedule_meetings":
            response = [
                f"✅ Batch Schedule Complete!",
                "",
                f"📊 Summary:",
                f"   Total: {result.get('total_meetings')}",
                f"   ✅ Successful: {result.get('successful')}",
                f"   ❌ Failed: {result.get('failed')}",
                ""
            ]
            
            for item in result.get('results', []):
                if item.get('status') == 'success':
                    meeting = item.get('result', {})
                    response.append(f"✅ Meeting {item.get('meeting_number')}: {meeting.get('title')}")
                    response.append(f"   🆔 {meeting.get('event_id')}")
                    if meeting.get('meet_link') != 'No Meet link':
                        response.append(f"   🔗 {meeting.get('meet_link')}")
                else:
                    response.append(f"❌ Meeting {item.get('meeting_number')}: {item.get('meeting_title', 'Unknown')}")
                    response.append(f"   Error: {item.get('error')}")
                response.append("")
            
            response.append("👉 Check your calendar: https://calendar.google.com")
            return "\n".join(response)
        
        elif function_name == "batch_reschedule_meetings":
            response = [
                f"✅ Batch Reschedule Complete!",
                "",
                f"📊 Summary:",
                f"   Total: {result.get('total_meetings')}",
                f"   ✅ Successful: {result.get('successful')}",
                f"   ❌ Failed: {result.get('failed')}",
                ""
            ]
            
            for item in result.get('results', []):
                if item.get('status') == 'success':
                    meeting = item.get('result', {})
                    response.append(f"✅ Meeting {item.get('meeting_number')}: {meeting.get('title')}")
                    response.append(f"   🕒 New time: {meeting.get('new_start_time')}")
                else:
                    response.append(f"❌ Meeting {item.get('meeting_number')}: {item.get('event_id')}")
                    response.append(f"   Error: {item.get('error')}")
                response.append("")
            
            return "\n".join(response)
        
        elif function_name == "batch_cancel_meetings":
            response = [
                f"✅ Batch Cancel Complete!",
                "",
                f"📊 Summary:",
                f"   Total: {result.get('total_meetings')}",
                f"   ✅ Cancelled: {result.get('successful')}",
                f"   ❌ Failed: {result.get('failed')}",
                ""
            ]
            
            for item in result.get('results', []):
                if item.get('status') == 'success':
                    meeting = item.get('result', {})
                    response.append(f"✅ Meeting {item.get('meeting_number')}: {meeting.get('title')}")
                    response.append(f"   Status: Cancelled")
                else:
                    response.append(f"❌ Meeting {item.get('meeting_number')}: {item.get('event_id')}")
                    response.append(f"   Error: {item.get('error')}")
                response.append("")
            
            return "\n".join(response)
        
        if function_name == "schedule_meeting":
            response = [
                "✅ Meeting scheduled successfully!",
                "",
                "📋 Meeting Details:",
                f"   📝 Title: {result.get('title')}",
                f"   📅 Date: {result.get('start_time', '').split('T')[0]}",
                f"   🕒 Time: {result.get('start_time')} to {result.get('end_time')}",
                f"   🆔 Event ID: {result.get('event_id')}",
            ]
            
            if result.get('meet_link') != 'No Meet link':
                response.append(f"   🔗 Meet Link: {result.get('meet_link')}")
            
            if result.get('attendees'):
                response.append(f"   👥 Attendees: {', '.join(result.get('attendees'))}")
            
            response.extend([
                f"   🌐 Calendar: {result.get('html_link')}",
                "",
                "👉 Check your Google Calendar: https://calendar.google.com"
            ])
            
            return "\n".join(response)
            
        elif function_name == "reschedule_meeting":
            return "\n".join([
                "✅ Meeting rescheduled successfully!",
                "",
                f"   📝 Title: {result.get('title')}",
                f"   🕒 New Time: {result.get('new_start_time')} to {result.get('new_end_time')}",
                f"   📧 Attendees Notified: {result.get('attendees_notified')}",
                "",
                "👉 Check your Google Calendar: https://calendar.google.com"
            ])
            
        elif function_name == "cancel_meeting":
            return "\n".join([
                "✅ Meeting cancelled successfully!",
                "",
                f"   📝 Title: {result.get('title')}",
                f"   ❌ Status: {result.get('status')}",
                f"   📧 Attendees Notified: {result.get('attendees_notified')}",
                "",
                "👉 Check your Google Calendar: https://calendar.google.com"
            ])
        
        return str(result)
    
    def close(self):
        """Cleanup"""
        if self.mcp_process:
            self.mcp_process.terminate()
            self.mcp_process.wait()

def main():
    """Main interactive loop"""
    print("="*70)
    print("🗓️  NATURAL LANGUAGE CALENDAR SCHEDULER")
    print("="*70)
    print("\nTalk to me naturally! Examples:")
    print("  • Schedule a team meeting tomorrow at 2pm for 1 hour")
    print("  • Book a 1-on-1 with john@example.com next Monday at 10am")
    print("  • Reschedule the last meeting to 3pm")
    print("  • Cancel my last meeting")
    print("  • Schedule a standup at 9:30am tomorrow with the dev team")
    print("\nType 'exit' or 'quit' to leave")
    print("="*70 + "\n")
    
    scheduler = NaturalLanguageScheduler()
    
    try:
        while True:
            user_input = input("💬 You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in ['exit', 'quit', 'bye', 'goodbye']:
                print("\n👋 Goodbye! Have a productive day!\n")
                break
            
            # Process the natural language input
            response = scheduler.process_natural_language(user_input)
            
            print(f"\n🤖 Assistant:\n{response}\n")
            print("-" * 70 + "\n")
            
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!\n")
    finally:
        scheduler.close()

if __name__ == "__main__":
    main()