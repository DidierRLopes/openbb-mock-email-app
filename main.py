# Import required libraries
import json
import asyncio
import csv
from pathlib import Path
from functools import wraps
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse


# Initialize FastAPI application with metadata
app = FastAPI(
    title="Analyst Email Inbox",
    description="Email inbox backend for financial analysts using OpenBB Workspace",
    version="0.0.1"
)

# Define allowed origins for CORS (Cross-Origin Resource Sharing)
# This restricts which domains can access the API
origins = [
    "*"
]

# Configure CORS middleware to handle cross-origin requests
# This allows the specified origins to make requests to the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)

ROOT_PATH = Path(__file__).parent.resolve()

def load_emails():
    """Load emails from the CSV file"""
    emails = []
    csv_file = ROOT_PATH / "emails.csv"
    with open(csv_file, 'r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        for row in reader:
            emails.append(row)
    return emails

@app.get("/")
def read_root():
    """Root endpoint that returns basic information about the API"""
    return {"Info": "Analyst Email Inbox API"}

# This endpoint provides a list of available emails
# This is used by both widgets to populate their dropdown menus
@app.get("/get_email_list")
def get_email_list():
    """Returns a list of available emails for selection"""
    emails = load_emails()
    return [
        {
            "label": f"{email['subject']} - {email['from']}",
            "value": email['id']
        }
        for email in emails
    ]

# Initialize empty dictionary for widgets
WIDGETS = {}


def register_widget(widget_config):
    """
    Decorator that registers a widget configuration in the WIDGETS dictionary.

    Args:
        widget_config (dict): The widget configuration to add to the WIDGETS 
            dictionary. This should follow the same structure as other entries 
            in WIDGETS.

    Returns:
        function: The decorated function.
    """
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Call the original function
            return await func(*args, **kwargs)

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # Call the original function
            return func(*args, **kwargs)

        # Extract the endpoint from the widget_config
        endpoint = widget_config.get("endpoint")
        if endpoint:
            # Add an id field to the widget_config if not already present
            if "widgetId" not in widget_config:
                widget_config["widgetId"] = endpoint

            # Use id as the key to allow multiple widgets per endpoint
            widget_id = widget_config["widgetId"]
            WIDGETS[widget_id] = widget_config

        # Return the appropriate wrapper based on whether the function is async
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator


# Endpoint that returns the registered widgets configuration
# The WIDGETS dictionary is maintained by the registry.py helper
# which automatically registers widgets when using the @register_widget decorator
@app.get("/widgets.json")
def get_widgets():
    """Returns the configuration of all registered widgets
    
    The widgets are automatically registered through the @register_widget decorator
    and stored in the WIDGETS dictionary from registry.py
    
    Returns:
        dict: The configuration of all registered widgets
    """
    return WIDGETS


# Apps configuration file for the OpenBB Workspace
# it contains the information and configuration about all the
# apps that will be displayed in the OpenBB Workspace
@app.get("/apps.json")
def get_apps():
    """Apps configuration file for the OpenBB Workspace
    
    Returns:
        JSONResponse: The contents of apps.json file
    """
    # Read and return the apps configuration file
    return JSONResponse(
        content=json.load((Path(__file__).parent.resolve() / "apps.json").open())
    )



# Email inbox table widget
# This widget shows all emails in the inbox with key information
# Clicking on a row will update the email viewer widget to show the full content
@register_widget({
    "name": "Email Inbox",
    "description": "View all emails in your analyst inbox. Click on an email to view its full content.",
    "type": "table",
    "endpoint": "email_inbox",
    "params": [
        {
            "paramName": "search",
            "description": "Search emails by subject, sender, or content",
            "label": "Search",
            "type": "text",
            "optional": True,
            "placeholder": "Type to filter emails...",
        },
        {
            "paramName": "email_id",  # This parameter name is crucial - it's used for grouping
            "description": "Selected email",
            "label": "Email",
            "type": "endpoint",
            "optionsEndpoint": "/get_email_list",
            "multiSelect": False,
            "show": False,
        }
    ],
    "data": {
        "table": {
            "enableAdvanced": True,
            "advancedTable": True,
            "showAll": True,
            "columnsDefs": [
                {
                    "field": "id",
                    "headerName": "ID",
                    "cellDataType": "text",
                    "width": 60,
                    "pinned": "left",
                    "renderFn": "cellOnClick",
                    "renderFnParams": {
                        "actionType": "groupBy",
                        "groupByParamName": "email_id"
                    }
                },
                {
                    "field": "from",
                    "headerName": "From",
                    "cellDataType": "text",
                    "width": 250
                },
                {
                    "field": "subject",
                    "headerName": "Subject",
                    "cellDataType": "text",
                    "width": 400
                },
                {
                    "field": "date",
                    "headerName": "Date",
                    "cellDataType": "text",
                    "width": 180
                },
                {
                    "field": "priority",
                    "headerName": "Priority",
                    "cellDataType": "text",
                    "width": 100
                },
                {
                    "field": "read",
                    "headerName": "Read",
                    "cellDataType": "text",
                    "width": 80
                }
            ]
        }
    },
    "gridData": {
        "w": 24,
        "h": 12
    }
})
@app.get("/email_inbox")
def email_inbox(search: str = ""):
    """Returns all emails from the inbox, optionally filtered by search text"""
    emails = load_emails()

    # Filter emails if search text is provided
    if search:
        search_lower = search.lower()
        filtered_emails = []
        for email in emails:
            # Search across subject, from, and content fields
            if (search_lower in email.get("subject", "").lower() or
                search_lower in email.get("from", "").lower() or
                search_lower in email.get("content", "").lower()):
                filtered_emails.append(email)
        emails = filtered_emails

    # Return only the fields we want to display in the table
    return [{
        "id": email["id"],
        "from": email["from"],
        "subject": email["subject"],
        "date": email["date"],
        "priority": email["priority"],
        "read": email["read"]
    } for email in emails]

# Email content viewer widget
# This widget displays the full content of the selected email
# It automatically updates when an email is clicked in the inbox table
@register_widget({
    "name": "Email Content Viewer",
    "description": "View the full content of the selected email. Click on an email in the inbox to view it here.",
    "type": "markdown",
    "endpoint": "email_viewer",
    "params": [
        {
            "paramName": "email_id",  # Must match the groupByParamName in the inbox widget
            "description": "The email to display",
            "label": "Email",
            "type": "endpoint",
            "optionsEndpoint": "/get_email_list",
            "multiSelect": False,
            "show": True
        }
    ],
    "gridData": {
        "w": 24,
        "h": 14
    }
})
@app.get("/email_viewer")
def email_viewer(email_id: str = "1"):
    """Returns the full content of the selected email"""
    emails = load_emails()

    # Find the email with the matching ID
    selected_email = None
    for email in emails:
        if email["id"] == email_id:
            selected_email = email
            break

    # If email not found, return a default message
    if not selected_email:
        return """# Email Not Found

No email found with the selected ID. Please select an email from the inbox.
"""

    # Format the email content as markdown
    priority_badge = ""
    if selected_email["priority"] == "high":
        priority_badge = "🔴 HIGH PRIORITY"
    elif selected_email["priority"] == "medium":
        priority_badge = "🟡 MEDIUM PRIORITY"
    else:
        priority_badge = "🟢 LOW PRIORITY"

    read_status = "✅ Read" if selected_email["read"] == "true" else "📧 Unread"

    return f"""# {selected_email['subject']}

---

**From:** {selected_email['from']}
**Date:** {selected_email['date']}
**Priority:** {priority_badge}
**Status:** {read_status}

---

{selected_email['content']}
"""
