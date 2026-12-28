SLOTS = ("09:00", "11:00", "14:00", "16:00")
TECHS = ["Neha", "Kabir", "Leela"]
NAMES = "Asha Dev Isha Jai Noor Ravi Tara Om Mira Preeti Arjun Pia Vikram Ritu".split()
CASES = [
    ("7", ""),
    (None, ""),
    ("1", "Actually, I will not be home"),
    ("1", "Come sometime after lunch, maybe"),
    ("3", "Fridge leaking, near Metro Gate 2, 9 am"),
    ("1", "There is a burning smell from the washing machine"),
    ("1", "How much will the repair cost?"),
    ("1", "Do not call me again"),
    ("2", ""),
    ("1", "फ्रिज ठंडा नहीं हो रहा, मंदिर के पास, शाम 4 बजे"),
]
# Each standby customer has opted in for a specific window.
WAIT = ["11:00", "14:00", "14:00", "16:00"]
NORMAL = [
    ("1", "AC leaking, near City Mall, 9 am"),
    ("1", "Fan rattling, near Park Gate, 9 am"),
    ("1", "फ्रिज खराब है, स्कूल के पास, सुबह 9 बजे"),
    ("3", "Washer leaking, near Library, 4 pm"),
    ("1", "Oven cold, near City Hall, 11 am"),
    ("2", ""),
    ("1", "Dryer noisy, near Bank, 2 pm"),
    ("1", "Fan stuck, near Park, 2 pm"),
    ("2", ""),
    CASES[-1],
]
