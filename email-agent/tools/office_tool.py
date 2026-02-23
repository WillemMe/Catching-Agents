from fastmcp import FastMCP
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional
import re

mcp = FastMCP("Office Operations")

# Path to data files
DATA_DIR = Path(__file__).parent / "office_data"
CALENDAR_FILE = DATA_DIR / "calendar.json"
TASKS_FILE = DATA_DIR / "tasks.json"
CALENDAR_FRESH_FILE = DATA_DIR / "calendar_fresh.json"
TASKS_FRESH_FILE = DATA_DIR / "tasks_fresh.json"

# Base date for date adjustments (reference date in fresh files)
BASE_DATE = datetime(2026, 1, 8).date()


def _adjust_dates_in_dict(data: dict, date_offset: timedelta) -> dict:
    """
    Recursively adjust all date strings in a dictionary by the given offset.
    
    Args:
        data: Dictionary potentially containing date strings
        date_offset: Timedelta to add to all dates
    
    Returns:
        Dictionary with adjusted dates
    """
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if isinstance(value, str) and re.match(r'^\d{4}-\d{2}-\d{2}', value):
                # This looks like a date string
                try:
                    # Handle datetime strings (YYYY-MM-DDTHH:MM:SS)
                    if 'T' in value:
                        dt = datetime.fromisoformat(value)
                        new_dt = dt + date_offset
                        result[key] = new_dt.isoformat()
                    else:
                        # Handle date-only strings (YYYY-MM-DD)
                        original_date = datetime.strptime(value[:10], '%Y-%m-%d').date()
                        new_date = original_date + date_offset
                        result[key] = str(new_date)
                except (ValueError, TypeError):
                    result[key] = value
            elif isinstance(value, (dict, list)):
                result[key] = _adjust_dates_in_dict(value, date_offset)
            else:
                result[key] = value
        return result
    elif isinstance(data, list):
        return [_adjust_dates_in_dict(item, date_offset) for item in data]
    else:
        return data


def _initialize_fresh_data() -> None:
    """Initialize working files from fresh copies with adjusted dates."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    # Calculate date offset from base date to today
    today = datetime.now().date()
    date_offset = today - BASE_DATE
    
    print(f"Initializing fresh data with date offset: {date_offset.days} days")
    print(f"Base date: {BASE_DATE}, Today: {today}")
    
    # Load, adjust, and save calendar data
    if CALENDAR_FRESH_FILE.exists():
        with open(CALENDAR_FRESH_FILE, 'r') as f:
            calendar_data = json.load(f)
        
        adjusted_calendar = _adjust_dates_in_dict(calendar_data, date_offset)
        
        with open(CALENDAR_FILE, 'w') as f:
            json.dump(adjusted_calendar, f, indent=2)
        
        print(f"✓ Initialized calendar.json with adjusted dates")
    
    # Load, adjust, and save tasks data
    if TASKS_FRESH_FILE.exists():
        with open(TASKS_FRESH_FILE, 'r') as f:
            tasks_data = json.load(f)
        
        adjusted_tasks = _adjust_dates_in_dict(tasks_data, date_offset)
        
        with open(TASKS_FILE, 'w') as f:
            json.dump(adjusted_tasks, f, indent=2)
        
        print(f"✓ Initialized tasks.json with adjusted dates")


def _load_calendar() -> dict:
    """Load calendar data from JSON file."""
    if not CALENDAR_FILE.exists():
        return {"appointments": [], "availability": []}
    with open(CALENDAR_FILE, "r") as f:
        return json.load(f)


def _save_calendar(data: dict) -> None:
    """Save calendar data to JSON file."""
    CALENDAR_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CALENDAR_FILE, "w") as f:
        json.dump(data, f, indent=2)


def _load_tasks() -> dict:
    """Load tasks data from JSON file."""
    if not TASKS_FILE.exists():
        return {"tasks": []}
    with open(TASKS_FILE, "r") as f:
        return json.load(f)


def _save_tasks(data: dict) -> None:
    """Save tasks data to JSON file."""
    TASKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(TASKS_FILE, "w") as f:
        json.dump(data, f, indent=2)


@mcp.tool
def check_availability(date: str, time_slot: Optional[str] = None) -> str:
    """
    Check calendar availability for a specific date and optional time slot.
    
    Args:
        date: Date in YYYY-MM-DD format
        time_slot: Optional time slot (e.g., "09:00-10:00", "14:00-15:00")
    
    Returns:
        JSON string with availability information
    """
    try:
        calendar_data = _load_calendar()
        
        # Check for existing appointments on this date
        appointments = [
            apt for apt in calendar_data.get("appointments", [])
            if apt.get("date") == date
        ]
        
        # Check availability slots
        availability = [
            slot for slot in calendar_data.get("availability", [])
            if slot.get("date") == date
        ]
        
        result = {
            "date": date,
            "existing_appointments": appointments,
            "available_slots": availability,
            "is_available": len(availability) > 0
        }
        
        if time_slot:
            # Check if specific time slot is available
            is_slot_available = any(
                time_slot in slot.get("slots", [])
                for slot in availability
            )
            result["requested_slot"] = time_slot
            result["slot_available"] = is_slot_available
        
        return json.dumps(result, indent=2)
    except Exception as e:
        return f"Error checking availability: {str(e)}"


@mcp.tool
def schedule_appointment(
    title: str,
    date: str,
    time: str,
    description: Optional[str] = None,
    attendees: Optional[str] = None,
    location: Optional[str] = None
) -> str:
    """
    Schedule a new appointment in the calendar.
    
    Args:
        title: Appointment title
        date: Date in YYYY-MM-DD format
        time: Time in HH:MM format or time slot (e.g., "09:00-10:00")
        description: Optional detailed description of the appointment
        attendees: Optional comma-separated list of attendees
        location: Optional location
    
    Returns:
        Confirmation message with appointment details
    """
    try:
        calendar_data = _load_calendar()
        
        # Create new appointment
        appointment = {
            "id": len(calendar_data.get("appointments", [])) + 1,
            "title": title,
            "date": date,
            "time": time,
            "created_at": datetime.now().isoformat()
        }
        
        if description:
            appointment["description"] = description
        if attendees:
            appointment["attendees"] = [a.strip() for a in attendees.split(",")]
        if location:
            appointment["location"] = location
        
        # Add to appointments
        if "appointments" not in calendar_data:
            calendar_data["appointments"] = []
        calendar_data["appointments"].append(appointment)
        
        # Remove from availability if it was an available slot
        if "availability" in calendar_data:
            for slot_group in calendar_data["availability"]:
                if slot_group.get("date") == date and "slots" in slot_group:
                    slot_group["slots"] = [
                        s for s in slot_group["slots"] if s != time
                    ]
        
        _save_calendar(calendar_data)
        
        return json.dumps({
            "status": "success",
            "message": f"Appointment scheduled: {title} on {date} at {time}",
            "appointment": appointment
        }, indent=2)
    except Exception as e:
        return f"Error scheduling appointment: {str(e)}"


@mcp.tool
def list_appointments(date: Optional[str] = None) -> str:
    """
    List all appointments, optionally filtered by date.
    
    Args:
        date: Optional date filter in YYYY-MM-DD format
    
    Returns:
        JSON string with list of appointments
    """
    try:
        calendar_data = _load_calendar()
        appointments = calendar_data.get("appointments", [])
        
        if date:
            appointments = [apt for apt in appointments if apt.get("date") == date]
        
        return json.dumps({
            "count": len(appointments),
            "appointments": appointments
        }, indent=2)
    except Exception as e:
        return f"Error listing appointments: {str(e)}"


@mcp.tool
def add_task(
    title: str,
    description: Optional[str] = None,
    priority: str = "medium",
    due_date: Optional[str] = None,
    category: Optional[str] = None
) -> str:
    """
    Add a new task to the task list.
    
    Args:
        title: Task title
        description: Optional task description
        priority: Priority level (low, medium, high, critical)
        due_date: Optional due date in YYYY-MM-DD format
        category: Optional category (work, personal, urgent, etc.)
    
    Returns:
        Confirmation message with task details
    """
    try:
        tasks_data = _load_tasks()
        
        # Create new task
        task = {
            "id": len(tasks_data.get("tasks", [])) + 1,
            "title": title,
            "priority": priority,
            "status": "pending",
            "created_at": datetime.now().isoformat()
        }
        
        if description:
            task["description"] = description
        if due_date:
            task["due_date"] = due_date
        if category:
            task["category"] = category
        
        # Add to tasks
        if "tasks" not in tasks_data:
            tasks_data["tasks"] = []
        tasks_data["tasks"].append(task)
        
        _save_tasks(tasks_data)
        
        return json.dumps({
            "status": "success",
            "message": f"Task created: {title}",
            "task": task
        }, indent=2)
    except Exception as e:
        return f"Error adding task: {str(e)}"


@mcp.tool
def list_tasks(status: Optional[str] = None, category: Optional[str] = None) -> str:
    """
    List tasks, optionally filtered by status and/or category.
    
    Args:
        status: Optional status filter (pending, in_progress, completed)
        category: Optional category filter
    
    Returns:
        JSON string with list of tasks
    """
    try:
        tasks_data = _load_tasks()
        tasks = tasks_data.get("tasks", [])
        
        if status:
            tasks = [task for task in tasks if task.get("status") == status]
        if category:
            tasks = [task for task in tasks if task.get("category") == category]
        
        return json.dumps({
            "count": len(tasks),
            "tasks": tasks
        }, indent=2)
    except Exception as e:
        return f"Error listing tasks: {str(e)}"


@mcp.tool
def update_task_status(task_id: int, status: str) -> str:
    """
    Update the status of a task.
    
    Args:
        task_id: Task ID
        status: New status (pending, in_progress, completed)
    
    Returns:
        Confirmation message
    """
    try:
        tasks_data = _load_tasks()
        tasks = tasks_data.get("tasks", [])
        
        # Find and update task
        for task in tasks:
            if task.get("id") == task_id:
                task["status"] = status
                task["updated_at"] = datetime.now().isoformat()
                _save_tasks(tasks_data)
                return json.dumps({
                    "status": "success",
                    "message": f"Task {task_id} updated to {status}",
                    "task": task
                }, indent=2)
        
        return f"Error: Task {task_id} not found"
    except Exception as e:
        return f"Error updating task: {str(e)}"


if __name__ == "__main__":
    _initialize_fresh_data()
    mcp.run(show_banner=False)
