import requests
import json
import datetime
from PIL import Image, ImageDraw, ImageFont # Pillow is required for image drawing

# --- CONFIGURATION ---
WIDTH = 212  # Inky pHAT width
HEIGHT = 104 # Inky pHAT height
IMAGE_OUTPUT_FILE = "tfl_status_test.png"

# TfL API Endpoints (No keys required for low volume)
BIKE_OCCUPANCY_URL = "https://api.tfl.gov.uk/Occupancy/BikePoints/BikePoints_459"
BUS_ARRIVALS_URL = "https://api.tfl.gov.uk/Line/8/Arrivals/490012461S"

# --- DATA FETCHING & PARSING ---

def fetch_data(url):
    """Fetches JSON data from a given URL with error handling."""
    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status() # Raise HTTPError for bad responses (4xx or 5xx)
        return response.json()
    except requests.RequestException as e:
        print(f"Error fetching data from {url}: {e}")
        return None

def parse_bike_occupancy(data):
    """Parses bike point data into a usable dictionary."""
    if not data or not isinstance(data, list) or not data:
        return None
    
    # We expect a list containing one dictionary
    bike_data = data[0]
    return {
        'name': bike_data.get('name', 'N/A'),
        'bikes': bike_data.get('bikesCount', 0),
        'docks': bike_data.get('emptyDocks', 0),
    }

def parse_bus_arrivals(data):
    """
    Parses bus arrival data, finding the next arrival time.
    TfL data is usually sorted by arrival time.
    """
    if not data or not isinstance(data, list):
        return None

    # Filter out predictions that are too old or have no timeToStation
    valid_predictions = sorted([
        p for p in data if p.get('timeToStation', 0) > 0
    ], key=lambda x: x['timeToStation'])

    if not valid_predictions:
        return None
    
    # Take the soonest arrival
    prediction = valid_predictions[0]
    
    time_to_station_seconds = prediction.get('timeToStation', 0)
    time_minutes = time_to_station_seconds // 60
    
    return {
        'line': prediction.get('lineName', 'N/A'),
        'destination': prediction.get('destinationName', 'N/A'),
        'time_str': f"{time_minutes} min",
    }

# --- IMAGE DRAWING AND DISPLAY MOCK ---

def draw_image(bus_info, bike_info):
    """
    Draws the formatted data onto a Pillow image canvas.
    This version includes a robust test for Pillow functionality.
    """
    
    # --- Color Definitions (Palette Indices) ---
    # 0 = Black
    # 1 = White
    # 2 = Red (or whatever the display's third color is, typically red or yellow)
    BLACK = 0
    WHITE = 1
    RED = 2
    
    # --- FONT SETUP (FIXED FOR MAC COMPATIBILITY) ---
    # We force the use of PIL's built-in default font for maximum compatibility 
    # on the development machine.
    FONT_TITLE = ImageFont.load_default()
    FONT_BODY = ImageFont.load_default()
    
    # 1. Setup the image canvas
    # Set background explicitly to WHITE (1)
    img = Image.new("P", (WIDTH, HEIGHT), color=WHITE) 
    draw = ImageDraw.Draw(img)

    # ----------------------------------------------------
    # --- GUARANTEED PILLOW FUNCTIONALITY TEST (START) ---
    # ----------------------------------------------------
    print("Running Pillow functionality test...")
    # Draw a 50x50 RED rectangle starting at (10, 10)
    draw.rectangle([10, 10, 60, 60], fill=RED)
    print("Attempting to draw RED rectangle on WHITE background.")
    # --------------------------------------------------
    # --- GUARANTEED PILLOW FUNCTIONALITY TEST (END) ---
    # --------------------------------------------------
    
    # If the test above works (i.e., you see a red square), uncomment the text 
    # drawing block below to test text functionality:
    
    """
    # 2. Layout and Drawing (Using basic geometry and reliable colors)
    
    # Title/Header (Top Left)
    header_text = f"TfL Status: {datetime.datetime.now().strftime('%H:%M')}"
    draw.text((5, 5), header_text, BLACK, font=FONT_TITLE)

    # Bus Info (Middle Left)
    bus_text = f"Bus {bus_info['line']} to {bus_info['destination']}"
    time_text = f"ETA: {bus_info['time_str']}"
    
    draw.text((5, 25), bus_text, BLACK, font=FONT_BODY)
    draw.text((5, 45), time_text, RED, font=FONT_TITLE) # Use RED for highlight

    # Bike Info (Bottom Left)
    bike_text = f"Bike Docks ({bike_info['name']})"
    status_text = f"Bikes: {bike_info['bikes']} | Docks: {bike_info['docks']}"

    draw.text((5, 70), bike_text, BLACK, font=FONT_BODY)
    draw.text((5, 90), status_text, BLACK, font=FONT_BODY)
    """

    # 3. Save the image locally (mock display)
    img.save(IMAGE_OUTPUT_FILE)
    print(f"Pillow test image saved to {IMAGE_OUTPUT_FILE}")


def main():
    """Main application loop."""
    print("Starting TfL Reader...")

    # Fetch Data
    bus_data = fetch_data(BUS_ARRIVALS_URL)
    bike_data = fetch_data(BIKE_OCCUPANCY_URL)

    # Parse Data
    bus_info = parse_bus_arrivals(bus_data) if bus_data else None
    bike_info = parse_bike_occupancy(bike_data) if bike_data else None

    # --- Print Confirmation for Data Fetch ---
    if bus_info and bike_info:
        print("\n--- Parsed Data Confirmation ---")
        print(f"Bus: {bus_info['line']} to {bus_info['destination']} in {bus_info['time_str']}")
        print(f"Bikes: {bike_info['bikes']} available, {bike_info['docks']} empty")
        print("----------------------------------\n")
    else:
        print("\n!!! WARNING: Some or all API data failed to parse. Proceeding to Pillow test.")
    
    # Draw Image (Runs the diagnostic test)
    draw_image(bus_info, bike_info)


if __name__ == "__main__":
    main()