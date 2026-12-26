import os
import sys
import time
import requests
from io import BytesIO
from datetime import datetime
from dotenv import load_dotenv

from PIL import Image, ImageFont, ImageDraw

# Load environment variables from .env file
load_dotenv()

# --- Configuration (API Key is now optional for endpoints that don't need it) ---
# TFL_API_KEY is no longer strictly required for these public endpoints, but can be set in .env if needed for higher usage limits.
# TFL_API_KEY = os.getenv("TFL_API_KEY") 

BIKE_POINT_URL = "https://api.tfl.gov.uk/Occupancy/BikePoints/BikePoints_459"
BUS_ARRIVAL_URL_8 = "https://api.tfl.gov.uk/Line/8/Arrivals/490012461S"
BUS_ARRIVAL_URL_339 = "https://api.tfl.gov.uk/Line/339/Arrivals/490006904W"
REFRESH_INTERVAL = 300 # Refresh every 5 minutes (300 seconds)

# --- Inky Display Setup ---
# Using inky.auto to automatically detect and configure the display (including e673/Spectra 6)
from inky.auto import auto

# Initialize Inky display
try:
    # auto() detects the board and initializes the correct class with necessary parameters.
    inky_display = auto()
except Exception as e:
    # Print the specific error related to initialization and exit clearly.
    print(f"FATAL Inky initialization error: {e}")
    print("Please ensure your Inky display is correctly connected and the inky library is up to date.")
    sys.exit(1)
    
# Set up constants for the detected screen
WIDTH = inky_display.width
HEIGHT = inky_display.height
WHITE = inky_display.WHITE
BLACK = inky_display.BLACK
RED = inky_display.RED
# Note: For Spectra 6 (e673), COLOR_1 is white, COLOR_2 is black, COLOR_3 is red.
COLOR_1 = inky_display.WHITE
COLOR_2 = inky_display.BLACK
COLOR_3 = inky_display.RED

# --- Fonts ---
# Scaled up font sizes to better fit the 800x480 resolution.
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
try:
    FONT_TITLE = ImageFont.truetype(FONT_PATH, 36) # Larger title
    FONT_SUBHEAD = ImageFont.truetype(FONT_PATH, 24) # Medium subhead
    FONT_REGULAR = ImageFont.truetype(FONT_PATH, 28) # Larger content text
except IOError:
    print("Warning: Could not load specific font. Using default PIL font.")
    FONT_TITLE = ImageFont.load_default()
    FONT_SUBHEAD = ImageFont.load_default()
    FONT_REGULAR = ImageFont.load_default()


def fetch_data(url):
    """Fetches data from a given TfL API URL and returns the JSON payload."""
    try:
        # Use a short timeout to prevent the script from hanging indefinitely
        response = requests.get(url, timeout=5) 
        response.raise_for_status() 
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data from {url}: {e}")
        return None

def parse_bus_data(data, limit=2):
    """Parses the bus arrival predictions and returns the best arrival time."""
    if not data:
        return {"line": "N/A", "destination": "No arrivals", "time_str": "Unknown", "time_sec": 9999}

    bus_data = sorted([
        p for p in data if p.get('timeToStation', 0) > 0
    ], key=lambda x: x['timeToStation'])
    arrivals = []

    for b in bus_data[:limit]:
        time_to_station_sec = b.get('timeToStation', 0)
        if time_to_station_sec <= 90:
            time_str = "DUE, RUN"
        else:
            time_str = F"{int((time_to_station_sec-30)/60)}m"
        arrivals.append( {
            "time_str": time_str,
            "line": b.get("lineName", "N/A"),
            "destination": b.get("destinationName", "N/A")
        })

    return arrivals


def parse_bike_data(data):
    """Parses the bike point occupancy data."""
    if not data or not isinstance(data, list) or not data:
        return {"name": "Bike Point N/A", "bikes": 0, "docks": 0}

    bike_point = data[0]
    name = bike_point.get('name', 'Bike Point')
    bikes_count = bike_point.get('bikesCount', 0)
    ebikes_count = bike_point.get("eBikesCount")
    empty_docks = bike_point.get('emptyDocks', 0)

    # Shorten name for display
    short_name = name.split(',')[0]

    return {
        "name": short_name,
        "bikes": bikes_count,
        "ebikes": ebikes_count,
        "docks": empty_docks
    }
# --- Drawing Functions ---

def draw_image(bus_info, bike_info):
    """
    Renders the data onto the Inky display image buffer.
    """
    img = Image.new("P", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(img)
    
    current_time = datetime.now().strftime("%H:%M:%S")

    # 1. Header (Time & Info)
    draw.text((10, 5), "TfL Inky Status", fill=BLACK, font=FONT_TITLE)
    draw.text((WIDTH - 150, 15), current_time, fill=BLACK, font=FONT_SUBHEAD)
    draw.line([(0, 60), (WIDTH, 60)], fill=BLACK, width=3) # Thicker line for larger display
    
    y_offset = 80 # Start Y position for data

    # 2. Bus Data Section (Up to 3 Departures)
    draw.text((10, y_offset), "Upcoming Departures:", fill=BLACK, font=FONT_REGULAR)
    y_offset += 40
    
    if bus_info:
        for i, bus_data in enumerate(bus_info[:3]):
            # bus_data is now a dictionary
            bus_line = bus_data.get('line', 'N/A')
            bus_dest = bus_data.get('destination', 'Unknown')
            bus_time = bus_data.get('time_str', '??')

            # Line/Destination text (Left side)
            bus_line_text = f"Bus {bus_line} to {bus_dest}"
            draw.text((10, y_offset), bus_line_text, fill=COLOR_2, font=FONT_REGULAR)
            
            # Arrival Time (Right side)
            # Use RED if the time is "DUE"
            time_color = COLOR_3 if bus_time == "DUE" else COLOR_2
            
            # Calculate X position to align the time string on the right edge
            time_x = WIDTH - draw.textlength(bus_time, font=FONT_REGULAR) - 10
            draw.text((time_x, y_offset), bus_time, fill=time_color, font=FONT_REGULAR)
            
            y_offset += 45 # Increased spacing for larger screen
    else:
        draw.text((10, y_offset), "No bus data available.", fill=RED, font=FONT_REGULAR)
        y_offset += 60

    draw.line([(0, y_offset), (WIDTH, y_offset)], fill=BLACK, width=2)
    y_offset += 15

    # 3. Bike Data Section
    if bike_info:
        draw.text((10, y_offset), f"Bike Dock: {bike_info.get('name', 'N/A')}", fill=BLACK, font=FONT_REGULAR)
        y_offset += 40
        
        # Display stats
        bikes = f"Bikes: {bike_info.get('bikes', '??')}"
        ebikes = f"⚡️E-Bikes: {bike_info.get('ebikes', '??')}"
        # docks = f"Docks Available: {bike_info.get('docks', '??')}"

        draw.text((10, y_offset), bikes, fill=BLACK, font=FONT_REGULAR)
        draw.text((210, y_offset), ebikes, fill=BLACK, font=FONT_REGULAR) # Adjusted X position
        # draw.text((410, y_offset), docks, fill=BLACK, font=FONT_REGULAR) # Adjusted X position
    
    return img

# --- Main Logic ---

def main():
    """Fetches data, draws the image, and updates the display."""
    
    # API Key check removed as these public endpoints often do not require it for low-volume use.

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Starting data fetch and image generation...")
    
    # 1. Fetch Data

    bus_data_8 = fetch_data(BUS_ARRIVAL_URL_8)
    bus_data_339 = fetch_data(BUS_ARRIVAL_URL_339)
    bike_data = fetch_data(BIKE_POINT_URL)

    #2. Parse Data
    bus_info_8 = parse_bus_data(bus_data_8, limit=2)
    bus_info_339 = parse_bus_data(bus_data_339, limit=2)

    bus_info = bus_info_8 + bus_info_339  # Combine both bus lines into a single list
    bike_info = parse_bike_data(bike_data)

    print(f"Bus info: {bus_info}")
    print(f"Bike info {bike_info}")

    # 2. Render Image
    try:
        rendered_image = draw_image(bus_info, bike_info)
    except Exception as e:
        print(f"Error during drawing: {e}")
        # Optionally draw an error message on the screen before exit
        sys.exit(1)

    # 3. Display Image
    print("Sending image to Inky display...")
    # The InkyPHAT also benefits from dithering
    inky_display.set_image(rendered_image)
    inky_display.show()
    print("Display updated successfully.")


if __name__ == '__main__':
    # You would typically run this in a loop or via a cron job
    # For now, we run it once to test the display
    main()