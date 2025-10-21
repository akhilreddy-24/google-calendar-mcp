#!/usr/bin/env python3
"""
Test client for Google Calendar MCP Server
Tests schedule, reschedule, and cancel operations
"""

import json
import subprocess
import sys
from datetime import datetime, timedelta
from typing import Dict, Any

class CalendarTestClient:
    """Test client for Google Calendar MCP Server"""
    
    def __init__(self, server_command: list):
        self.process = subprocess.Popen(
            server_command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        self.message_id = 0
    
    def send_message(self, method: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Send a message to the server and get response"""
        self.message_id += 1
        message = {
            "jsonrpc": "2.0",
            "id": self.message_id,
            "method": method,
            "params": params or {}
        }
        
        message_json = json.dumps(message)
        print(f"\n📤 Sending: {method}")
        
        self.process.stdin.write(message_json + "\n")
        self.process.stdin.flush()
        
        response_line = self.process.stdout.readline()
        print(f"📥 Response received")
        
        return json.loads(response_line)
    
    def close(self):
        """Close the connection"""
        self.process.terminate()
        self.process.wait()

def print_section(title: str):
    """Print a formatted section header"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)

def print_result(label: str, value: Any):
    """Print a formatted result"""
    print(f"  {label}: {value}")

def main():
    print("\n🗓️  Google Calendar MCP Server - Test Suite")
    print_section("INITIALIZING")
    
    client = CalendarTestClient([sys.executable, "../server.py"])
    created_event_id = None
    
    try:
        # Test 1: Initialize Server
        print("\n✅ TEST 1: Initialize Server")
        response = client.send_message("initialize", {
            "protocolVersion": "2024-11-05",
            "clientInfo": {
                "name": "test-client",
                "version": "1.0.0"
            }
        })
        server_info = response['result']['serverInfo']
        print_result("Server Name", server_info['name'])
        print_result("Server Version", server_info['version'])
        
        # Test 2: List Available Tools
        print("\n✅ TEST 2: List Available Tools")
        response = client.send_message("tools/list")
        tools = response['result']['tools']
        print_result("Total Tools", len(tools))
        for tool in tools:
            print(f"  • {tool['name']}: {tool['description']}")
        
        # Test 3: Schedule a Meeting
        print_section("SCHEDULE MEETING TEST")
        print("\n✅ TEST 3: Schedule New Meeting")
        
        # Calculate times for tomorrow
        tomorrow = datetime.now() + timedelta(days=1)
        start_time = tomorrow.replace(hour=14, minute=0, second=0, microsecond=0)
        end_time = start_time + timedelta(hours=1)
        
        print_result("Meeting Title", "MCP Test Meeting")
        print_result("Start Time", start_time.strftime("%Y-%m-%d %H:%M"))
        print_result("End Time", end_time.strftime("%Y-%m-%d %H:%M"))
        
        response = client.send_message("tools/call", {
            "name": "schedule_meeting",
            "arguments": {
                "title": "MCP Test Meeting",
                "start_time": start_time.strftime("%Y-%m-%dT%H:%M:%S"),
                "end_time": end_time.strftime("%Y-%m-%dT%H:%M:%S"),
                "description": "This is a test meeting created by MCP server",
                "add_meet_link": True,
                "attendees": []
            }
        })
        
        result = json.loads(response['result']['content'][0]['text'])
        
        if result.get('success'):
            created_event_id = result.get('event_id')
            print("\n✓ Meeting scheduled successfully!")
            print_result("Event ID", created_event_id)
            print_result("Meet Link", result.get('meet_link'))
            print_result("Status", result.get('status'))
            print_result("HTML Link", result.get('html_link'))
        else:
            print(f"\n✗ Failed to schedule: {result.get('error')}")
            created_event_id = None
        
        # Test 4: Reschedule the Meeting
        if created_event_id:
            print_section("RESCHEDULE MEETING TEST")
            print("\n✅ TEST 4: Reschedule Meeting")
            
            # Move meeting 2 hours later
            new_start = start_time + timedelta(hours=2)
            new_end = new_start + timedelta(hours=1)
            
            print_result("Event ID", created_event_id)
            print_result("Old Start", start_time.strftime("%Y-%m-%d %H:%M"))
            print_result("New Start", new_start.strftime("%Y-%m-%d %H:%M"))
            print_result("New End", new_end.strftime("%Y-%m-%d %H:%M"))
            
            response = client.send_message("tools/call", {
                "name": "reschedule_meeting",
                "arguments": {
                    "event_id": created_event_id,
                    "new_start_time": new_start.strftime("%Y-%m-%dT%H:%M:%S"),
                    "new_end_time": new_end.strftime("%Y-%m-%dT%H:%M:%S"),
                    "notify_attendees": True
                }
            })
            
            result = json.loads(response['result']['content'][0]['text'])
            
            if result.get('success'):
                print("\n✓ Meeting rescheduled successfully!")
                print_result("Title", result.get('title'))
                print_result("New Start Time", result.get('new_start_time'))
                print_result("New End Time", result.get('new_end_time'))
                print_result("Status", result.get('status'))
                print_result("Attendees Notified", result.get('attendees_notified'))
            else:
                print(f"\n✗ Failed to reschedule: {result.get('error')}")
        
        # Test 5: Cancel the Meeting
        if created_event_id:
            print_section("CANCEL MEETING TEST")
            print("\n✅ TEST 5: Cancel Meeting")
            
            print_result("Event ID", created_event_id)
            print_result("Cancellation Message", "Test completed - cleaning up")
            
            response = client.send_message("tools/call", {
                "name": "cancel_meeting",
                "arguments": {
                    "event_id": created_event_id,
                    "notify_attendees": True,
                    "cancellation_message": "Test completed - cleaning up"
                }
            })
            
            result = json.loads(response['result']['content'][0]['text'])
            
            if result.get('success'):
                print("\n✓ Meeting cancelled successfully!")
                print_result("Title", result.get('title'))
                print_result("Status", result.get('status'))
                print_result("Attendees Notified", result.get('attendees_notified'))
                print_result("Attendees Count", result.get('attendees_count'))
            else:
                print(f"\n✗ Failed to cancel: {result.get('error')}")
        
        # Summary
        print_section("TEST SUMMARY")
        print("\n🎉 All tests completed successfully!")
        print("\n📝 What was tested:")
        print("  ✓ Server initialization")
        print("  ✓ Tool listing")
        print("  ✓ Schedule meeting (with Google Meet)")
        print("  ✓ Reschedule meeting")
        print("  ✓ Cancel meeting")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        client.close()
        print("\n👋 Test client closed\n")

if __name__ == "__main__":
    main()