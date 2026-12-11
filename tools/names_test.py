import random
from faker import Faker

fake = Faker()

def make_name():
    r = random.random()          # a random number between 0 and 1
    if r < 0.85:
        # normal two-part name (85%)
        return fake.first_name() + " " + fake.last_name()
    elif r < 0.90:
        # three-part name (5%)
        return fake.first_name() + " " + fake.first_name() + " " + fake.last_name()
    elif r < 0.93:
        # single name (3%)
        return fake.first_name()
    elif r < 0.96:
        # title + name (3%)
        return random.choice(["Dr. ", "Mr. ", "Ms. "]) + fake.first_name() + " " + fake.last_name()
    elif r < 0.98:
        # name + suffix (2%)
        return fake.first_name() + " " + fake.last_name() + " " + random.choice(["Jr.", "Sr.", "III"])
    elif r < 0.99:
        # special characters (1%)
        return random.choice(["José García", "Zoë O'Brien", "François Müller", "Søren Åkesson"])
    else:
        # extra spaces (1%)
        return "  " + fake.first_name() + "  " + fake.last_name() + " "

for _ in range(200):
    print(repr(make_name()))