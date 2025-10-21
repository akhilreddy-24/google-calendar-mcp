#!/usr/bin/env python3
"""
Simple HTTP server to serve the frontend
"""

import http.server
import socketserver
import os

PORT = 8000

class MyHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # Add CORS headers
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

# Change to directory containing index.html
web_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(web_dir)

with socketserver.TCPServer(("", PORT), MyHTTPRequestHandler) as httpd:
    print("="*60)
    print(f"🌐 Frontend Server Running!")
    print("="*60)
    print(f"\n📱 Open in browser:")
    print(f"   http://localhost:{PORT}")
    print(f"\n🎨 Frontend: http://localhost:{PORT}")
    print(f"🔧 API: http://localhost:5000")
    print("\nPress Ctrl+C to stop")
    print("="*60 + "\n")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n\n👋 Server stopped")