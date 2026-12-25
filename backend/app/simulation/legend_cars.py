"""Real crown jewel winners and Rookies of the Year from before the league, with
the car each one drove that day: for the Legends trading cards.
(year, driver, number, colors): colors is the year of his throwback scheme in
that number (base_throwbacks.json), a key of PAINT, or None for his champion
icon with that number (REAL_LIFE_CHAMPION_ICONS). PAINT is (background,
outline, number), a simple version of a car's look."""
PAINT = {
    "raybestos": ("#012f7b", "#ffffff", "#ffffff"),
    "kodak": ("#ffab01", "#000000", "#e22400"),
    "levi_garrett": ("#f5c518", "#1a1a1a", "#ffffff"),
    "farmers": ("#ffffff", "#c8202f", "#1f3f8f"), "quaker_state": ("#00713a", "#ffffff", "#ffffff"),
    "black_yellow": ("#000000", "#f5e642", "#f5e642"), "lime": ("#c8e030", "#000000", "#000000"),
    "teal": ("#0e5c73", "#ffffff", "#ffffff"), "petty": ("#15b0f0", "#ffffff", "#ffffff"),
    "black_red": ("#000000", "#c0272d", "#c0272d"), "yellow_black": ("#e0a83a", "#000000", "#000000"),
    "white_red": ("#ffffff", "#1a1a1a", "#c8202f"),
    "red_white": ("#c8202f", "#ffffff", "#ffffff"), "black_white": ("#111111", "#ffffff", "#ffffff"),
    "blue_white": ("#1b3a8c", "#ffffff", "#ffffff"), "white_black": ("#ffffff", "#111111", "#111111"),
    "lavender": ("#8d7bbf", "#1a1a1a", "#ffffff"),
    "purple": ("#5b2a86", "#ffffff", "#ffffff"),
    "petty_stp": ("#15b0f0", "#e2231a", "#ffffff"), "purolator": ("#ffffff", "#b51a00", "#a67b01"),
    "coca_cola": ("#c8202f", "#e2b23a", "#ffffff"),
    "bud_moore": ("#c8202f", "#111111", "#ffffff"), "matador": ("#ffffff", "#1f3f8f", "#c8202f"),
    "k_and_k": ("#e22400", "#000000", "#ffffff"), "gatorade": ("#0b7a3b", "#ffffff", "#f47b20"),
    "hardees": ("#ffffff", "#ff6a00", "#ff6a00"),
    "blue_yellow": ("#005cae", "#fecb3e", "#ffffff"),
    "miller_gold": ("#111111", "#e2b23a", "#ffffff"),
    "havoline_red": ("#111111", "#ffffff", "#e2231a"),
    "napa": ("#1b3a8c", "#ffffff", "#ffd400"),
    "bud_8": ("#d0121b", "#111111", "#ffffff"),
    "goodwrench": ("#111111", "#c8202f", "#ffffff"), "shell": ("#dd1d21", "#ffffff", "#fbce07"),
    "bass_pro": ("#111111", "#f58220", "#ffffff"),
    "orange": ("#ff6a00", "#ffffff", "#ffffff"),
    "monster_green": ("#111111", "#ffffff", "#7ac142"),
    "loves": ("#ffd400", "#111111", "#e2231a"),
    "valvoline": ("#ffffff", "#1b3a8c", "#c8202f"),
    "pfizer": ("#1b5fbf", "#ffffff", "#ffffff"), "kelloggs": ("#c8202f", "#ffd400", "#ffffff"),
    "kelloggs_yellow": ("#ffab01", "#e22400", "#e22400"), "citgo": ("#e8590c", "#ffffff", "#1b3a8c"),
    "miller_lite": ("#0042a9", "#a67b01", "#ffffff"),
    "target": ("#cc0000", "#ffffff", "#ffffff"),
}
# The built-in throwbacks (base_throwbacks.json) as Legends cards, "paint
# scheme" ones. Left out: movie characters, and a team rather than a driver.
NO_SCHEME_CARD = {("46", "Cole Trickle"), ("51", "Rowdy Burns"), ("26", "Ricky Bobby"), ("95", "Lightning McQueen"),
                  ("83", "Red Bull Racing")}
# An easter egg: the name Jimmie Johnson ran his one Truck Series race of 2008
# under (Bristol, for Randy Moss Motorsports). The card doesn't say so
# outright, but it's worth what a Jimmie Johnson card is and sits with his.
ALSO_KNOWN_AS = {"Jim Johnson": "Jimmie Johnson"}
JIM_JOHNSON = {"sub": "The #81 truck", "right": "Bristol", "lines": [("Truck", "#81"), ("Race", "Bristol, 2008"), ("Laps led", 28), ("Finished", "34th")],
               "text": "A Truck Series newcomer. Something about him looks familiar."}
CROWN_JEWELS = {
    "Daytona 500": [
        (1959, "Lee Petty", 42, None), (1960, "Junior Johnson", 27, 1960),
        (1962, "Fireball Roberts", 22, 1962), (1964, "Richard Petty", 43, None),
        (1965, "Fred Lorenzen", 28, 1963), (1966, "Richard Petty", 43, None),
        (1968, "Cale Yarborough", 21, 1966),
        (1971, "Richard Petty", 43, None), (1973, "Richard Petty", 43, None),
        (1974, "Richard Petty", 43, None), (1975, "Benny Parsons", 72, None), (1976, "David Pearson", 21, "purolator"),
        (1977, "Cale Yarborough", 11, None), (1978, "Bobby Allison", 15, 1978), (1979, "Richard Petty", 43, None),
        (1980, "Buddy Baker", 28, 1979), (1981, "Richard Petty", 43, None), (1982, "Bobby Allison", 88, "gatorade"),
        (1983, "Cale Yarborough", 28, 1985), (1984, "Cale Yarborough", 28, 1985), (1985, "Bill Elliott", 9, None),
        (1987, "Bill Elliott", 9, None), (1988, "Bobby Allison", 12, 1988),
        (1989, "Darrell Waltrip", 17, 1987),
        (1992, "Davey Allison", 28, 1992), (1993, "Dale Jarrett", 18, 1992),
        (1996, "Dale Jarrett", 88, None), (1997, "Jeff Gordon", 24, None),
        (1998, "Dale Earnhardt", 3, None), (1999, "Jeff Gordon", 24, None), (2000, "Dale Jarrett", 88, None),
        (2004, "Dale Earnhardt Jr.", 8, "bud_8"), (2005, "Jeff Gordon", 24, None), (2006, "Jimmie Johnson", 48, None),
        (2007, "Kevin Harvick", 29, "shell"), (2009, "Matt Kenseth", 17, None),
        (2012, "Matt Kenseth", 17, 2012),
        (2013, "Jimmie Johnson", 48, None), (2014, "Dale Earnhardt Jr.", 88, 2014), (2015, "Joey Logano", 22, None),
        (2016, "Denny Hamlin", 11, 2020), (2017, "Kurt Busch", 41, 2017), (2018, "Austin Dillon", 3, "white_red"),
        (2019, "Denny Hamlin", 11, 2020), (2020, "Denny Hamlin", 11, 2020), (2021, "Michael McDowell", 34, "loves"),
        (2022, "Austin Cindric", 2, 2022), (2023, "Ricky Stenhouse Jr.", 47, 2023), (2024, "William Byron", 24, 2018),
        (2025, "William Byron", 24, 2018), (2026, "Tyler Reddick", 45, "black_yellow"),
    ],
    "World 600": [
        (1961, "David Pearson", 3, "white_red"),
        (1963, "Fred Lorenzen", 28, 1963), (1965, "Fred Lorenzen", 28, 1963),
        (1968, "Buddy Baker", 3, "red_white"),
        (1970, "Donnie Allison", 27, "coca_cola"), (1971, "Bobby Allison", 12, "coca_cola"),
        (1972, "Buddy Baker", 11, "petty_stp"), (1973, "Buddy Baker", 71, "k_and_k"), (1974, "David Pearson", 21, "purolator"),
        (1975, "Richard Petty", 43, None), (1976, "David Pearson", 21, "purolator"), (1977, "Richard Petty", 43, None),
        (1978, "Darrell Waltrip", 88, 1977), (1979, "Darrell Waltrip", 88, 1977), (1980, "Benny Parsons", 27, 1979),
        (1981, "Bobby Allison", 28, "hardees"), (1982, "Neil Bonnett", 21, "purolator"), (1983, "Neil Bonnett", 75, 1983),
        (1984, "Bobby Allison", 22, None), (1985, "Darrell Waltrip", 11, "red_white"), (1986, "Dale Earnhardt", 3, None),
        (1988, "Darrell Waltrip", 17, 1987), (1989, "Darrell Waltrip", 17, 1987),
        (1990, "Rusty Wallace", 27, "miller_gold"), (1991, "Davey Allison", 28, 1992), (1992, "Dale Earnhardt", 3, None),
        (1993, "Dale Earnhardt", 3, None), (1994, "Jeff Gordon", 24, None), (1995, "Bobby Labonte", 18, None),
        (1996, "Dale Jarrett", 88, None), (1997, "Jeff Gordon", 24, None), (1998, "Jeff Gordon", 24, None),
        (1999, "Jeff Burton", 99, 1998), (2000, "Matt Kenseth", 17, None), (2001, "Jeff Burton", 99, "citgo"),
        (2002, "Mark Martin", 6, 2004), (2003, "Jimmie Johnson", 48, None), (2004, "Jimmie Johnson", 48, None),
        (2005, "Jimmie Johnson", 48, None),
        (2010, "Kurt Busch", 2, "miller_lite"),
        (2011, "Kevin Harvick", 29, 2011), (2013, "Kevin Harvick", 29, "red_white"),
        (2014, "Jimmie Johnson", 48, None), (2015, "Carl Edwards", 19, "havoline_red"), (2016, "Martin Truex Jr.", 78, None),
        (2017, "Austin Dillon", 3, "white_red"), (2018, "Kyle Busch", 18, None), (2019, "Martin Truex Jr.", 19, "bass_pro"),
        (2020, "Brad Keselowski", 2, None), (2021, "Kyle Larson", 5, None), (2022, "Denny Hamlin", 11, 2020),
        (2023, "Ryan Blaney", 12, None), (2024, "Christopher Bell", 20, "yellow_black"), (2025, "Ross Chastain", 1, "teal"),
        (2026, "Daniel Suarez", 7, "napa"),
    ],
    "Southern 500": [
        (1951, "Herb Thomas", 92, None),
        (1953, "Buck Baker", 87, None), (1954, "Herb Thomas", 92, None), (1955, "Herb Thomas", 92, None),
        (1956, "Curtis Turner", 99, "purple"), (1958, "Fireball Roberts", 22, "white_red"),
        (1960, "Buck Baker", 47, "black_white"),
        (1963, "Fireball Roberts", 22, "lavender"), (1964, "Buck Baker", 3, "white_red"),
        (1965, "Ned Jarrett", 11, None), (1967, "Richard Petty", 43, None),
        (1968, "Cale Yarborough", 21, 1966), (1970, "Buddy Baker", 6, "red_white"),
        (1971, "Bobby Allison", 12, "coca_cola"), (1972, "Bobby Allison", 12, "coca_cola"), (1973, "Cale Yarborough", 11, None),
        (1974, "Cale Yarborough", 11, None), (1975, "Bobby Allison", 16, "matador"), (1976, "David Pearson", 21, "purolator"),
        (1977, "David Pearson", 21, "purolator"), (1978, "Cale Yarborough", 11, None), (1979, "David Pearson", 2, "blue_yellow"),
        (1980, "Terry Labonte", 44, None), (1981, "Neil Bonnett", 21, "purolator"), (1982, "Cale Yarborough", 27, 1981),
        (1983, "Bobby Allison", 22, None), (1984, "Harry Gant", 33, 1991), (1985, "Bill Elliott", 9, None),
        (1987, "Dale Earnhardt", 3, None), (1988, "Bill Elliott", 9, None),
        (1989, "Dale Earnhardt", 3, None), (1990, "Dale Earnhardt", 3, None), (1991, "Harry Gant", 33, 1991),
        (1992, "Darrell Waltrip", 17, "blue_white"), (1993, "Mark Martin", 6, "valvoline"), (1994, "Bill Elliott", 11, 1992),
        (1995, "Jeff Gordon", 24, None), (1996, "Jeff Gordon", 24, None), (1997, "Jeff Gordon", 24, None),
        (1998, "Jeff Gordon", 24, None), (1999, "Jeff Burton", 99, 1998), (2000, "Bobby Labonte", 18, None),
        (2002, "Jeff Gordon", 24, None), (2003, "Terry Labonte", 5, None),
        (2004, "Jimmie Johnson", 48, None), (2005, "Greg Biffle", 16, 2003), (2006, "Greg Biffle", 16, 2003),
        (2007, "Jeff Gordon", 24, None), (2008, "Kyle Busch", 18, None), (2009, "Mark Martin", 5, "kelloggs_yellow"),
        (2010, "Denny Hamlin", 11, 2020), (2012, "Jimmie Johnson", 48, None),
        (2013, "Matt Kenseth", 20, "orange"), (2014, "Kevin Harvick", 4, None), (2015, "Carl Edwards", 19, "havoline_red"),
        (2016, "Martin Truex Jr.", 78, None), (2017, "Denny Hamlin", 11, 2020), (2018, "Brad Keselowski", 2, None),
        (2019, "Erik Jones", 20, "bud_moore"), (2020, "Kevin Harvick", 4, None), (2021, "Denny Hamlin", 11, 2020),
        (2022, "Erik Jones", 43, "petty"), (2023, "Kyle Larson", 5, None), (2024, "Chase Briscoe", 14, "red_white"),
        (2025, "Chase Briscoe", 19, "bass_pro"), (2026, "Christopher Bell", 20, "yellow_black"),
    ],
    "Brickyard 400": [
        (1994, "Jeff Gordon", 24, None), (1995, "Dale Earnhardt", 3, None), (1996, "Dale Jarrett", 88, None),
        (1997, "Ricky Rudd", 10, 1994), (1998, "Jeff Gordon", 24, None), (1999, "Dale Jarrett", 88, None),
        (2000, "Bobby Labonte", 18, None), (2001, "Jeff Gordon", 24, None), (2002, "Bill Elliott", 9, None),
        (2003, "Kevin Harvick", 29, "goodwrench"), (2004, "Jeff Gordon", 24, None), (2005, "Tony Stewart", 20, None),
        (2006, "Jimmie Johnson", 48, None), (2007, "Tony Stewart", 20, None), (2008, "Jimmie Johnson", 48, None),
        (2009, "Jimmie Johnson", 48, None),
        (2012, "Jimmie Johnson", 48, None), (2014, "Jeff Gordon", 24, None),
        (2015, "Kyle Busch", 18, None), (2016, "Kyle Busch", 18, None),
        (2018, "Brad Keselowski", 2, None), (2019, "Kevin Harvick", 4, None), (2020, "Kevin Harvick", 4, None),
        (2024, "Kyle Larson", 5, None), (2025, "Bubba Wallace", 23, "purple"), (2026, "Corey Heim", 67, "lime"),
    ],
    # The spring race, the crown jewel in the Winston 500 years.
    "Talladega 500": [
        (1971, "Donnie Allison", 21, "white_red"), (1972, "David Pearson", 21, "purolator"),
        (1973, "David Pearson", 21, "purolator"), (1974, "David Pearson", 21, "purolator"), (1975, "Buddy Baker", 15, "white_red"),
        (1976, "Buddy Baker", 15, "white_red"), (1977, "Darrell Waltrip", 88, 1977), (1978, "Cale Yarborough", 11, None),
        (1979, "Bobby Allison", 15, 1978), (1980, "Buddy Baker", 28, 1979), (1981, "Bobby Allison", 28, "hardees"),
        (1982, "Darrell Waltrip", 11, None), (1983, "Richard Petty", 43, None), (1984, "Cale Yarborough", 28, 1985),
        (1985, "Bill Elliott", 9, None), (1986, "Bobby Allison", 22, None), (1987, "Davey Allison", 28, 1988),
        (1989, "Davey Allison", 28, 1988), (1990, "Dale Earnhardt", 3, None),
        (1991, "Harry Gant", 33, 1991), (1992, "Davey Allison", 28, 1992),
    ],
}
# Rookies of the Year.
ROOKIES = [
    (1959, "Richard Petty", 43, None), (1960, "David Pearson", 67, "white_red"),
    (1967, "Donnie Allison", 12, "white_red"),
    (1977, "Ricky Rudd", 22, "white_red"),
    (1979, "Dale Earnhardt", 2, None),
    (1984, "Rusty Wallace", 88, "gatorade"),
    (1986, "Alan Kulwicki", 35, "white_red"), (1987, "Davey Allison", 28, 1988),
    (1993, "Jeff Gordon", 24, None), (1994, "Jeff Burton", 8, "raybestos"),
    (1999, "Tony Stewart", 20, None), (2000, "Matt Kenseth", 17, None),
    (2001, "Kevin Harvick", 29, 2001),
    (2005, "Kyle Busch", 5, "kelloggs"), (2006, "Denny Hamlin", 11, 2020),
    (2009, "Joey Logano", 20, "orange"),
    (2013, "Ricky Stenhouse Jr.", 17, "pfizer"), (2014, "Kyle Larson", 42, "target"), (2016, "Chase Elliott", 24, 2016),
    (2017, "Erik Jones", 77, "havoline_red"), (2018, "William Byron", 24, 2018),
    (2020, "Cole Custer", 41, "white_black"), (2021, "Chase Briscoe", 14, "red_white"), (2022, "Austin Cindric", 2, 2022),
    (2023, "Ty Gibbs", 54, "monster_green"), (2024, "Carson Hocevar", 77, "black_red"),
]

# Winners the game has nothing else on, so they only turn up on cards. Winner,
# number and career wins checked against Wikipedia, sponsor or colors against
# race results and articles (0.0.19.6). The white and black ones are cars whose
# colors couldn't be confirmed (the user's call, 0.0.20.0).
MORE_WINNERS = {
    # Not a crown jewel: the user's favorite underdog gets both his wins.
    "Chicagoland 400": [(2010, "David Reutimann", "00", 2010)],
    "Daytona 500": [
        (1961, "Marvin Panch", 20, "white_black"),
        (1967, "Mario Andretti", 11, "white_black"),
        (1969, "LeeRoy Yarbrough", 98, "white_black"),
        (1963, "Tiny Lund", 21, "red_white"), (1970, "Pete Hamilton", 40, 1970), (1972, "A.J. Foyt", 21, "purolator"),
        (1986, "Geoff Bodine", 5, "levi_garrett"), (1990, "Derrike Cope", 10, 1990), (1991, "Ernie Irvan", 4, "kodak"),
        (1994, "Sterling Marlin", 4, 1994), (1995, "Sterling Marlin", 4, 1994), (2001, "Michael Waltrip", 15, 2001),
        (2002, "Ward Burton", 22, 2002), (2003, "Michael Waltrip", 15, 2001), (2008, "Ryan Newman", 12, 2008),
        (2010, "Jamie McMurray", 1, 2010), (2011, "Trevor Bayne", 21, 2011),
    ],
    "World 600": [
        (1960, "Joe Lee Johnson", 89, "white_black"),
        (1962, "Nelson Stacy", 29, "white_black"),
        (1964, "Jim Paschal", 41, "white_black"),
        (1966, "Marvin Panch", 42, "white_black"),
        (1967, "Jim Paschal", 14, "white_black"),
        (1969, "LeeRoy Yarbrough", 98, "white_black"),
        (1987, "Kyle Petty", 21, "red_white"), (2006, "Kasey Kahne", 9, 2006), (2007, "Casey Mears", 25, 2007),
        (2008, "Kasey Kahne", 9, "red_white"), (2009, "David Reutimann", "00", 2009), (2012, "Kasey Kahne", 5, "quaker_state"),
    ],
    "Southern 500": [
        (1952, "Fonty Flock", 14, "white_black"),
        (1957, "Speedy Thompson", 46, "white_black"),
        (1959, "Jim Reed", 7, "white_black"),
        (1961, "Nelson Stacy", 29, "white_black"),
        (1962, "Larry Frank", 66, "white_black"),
        (1966, "Darel Dieringer", 16, "white_black"),
        (1969, "LeeRoy Yarbrough", 98, "white_black"),
        (1950, "Johnny Mantz", 98, "black_white"), (1986, "Tim Richmond", 25, 1986), (2001, "Ward Burton", 22, 2002),
        (2011, "Regan Smith", 78, 2011),
    ],
    "Brickyard 400": [
        (2010, "Jamie McMurray", 1, 2010), (2011, "Paul Menard", 27, 2011), (2013, "Ryan Newman", 39, "red_white"),
        (2017, "Kasey Kahne", 5, "farmers"),
    ],
    "Talladega 500": [
        (1988, "Phil Parsons", 55, "white_black"),
        (1970, "Pete Hamilton", 40, 1970), (1993, "Ernie Irvan", 4, "kodak")],
}
CAREER_WINS = {
    "Marvin Panch": 17, "Mario Andretti": 1, "LeeRoy Yarbrough": 14, "Joe Lee Johnson": 2, "Nelson Stacy": 4, "Jim Paschal": 25, "Fonty Flock": 19, "Speedy Thompson": 20, "Jim Reed": 7, "Larry Frank": 1, "Darel Dieringer": 7, "Phil Parsons": 1, "Glen Wood": 4, "Jack Smith": 21,
    "Tiny Lund": 5, "Pete Hamilton": 4, "A.J. Foyt": 7, "Geoff Bodine": 18, "Derrike Cope": 2, "Ernie Irvan": 15,
    "Sterling Marlin": 10, "Michael Waltrip": 4, "Ward Burton": 5, "Ryan Newman": 18, "Jamie McMurray": 7, "Trevor Bayne": 1,
    "Kyle Petty": 8, "Kasey Kahne": 18, "Casey Mears": 1, "David Reutimann": 2, "Johnny Mantz": 1, "Tim Richmond": 13,
    "Regan Smith": 1, "Paul Menard": 1,
}

CARS = {(race, year, name): (number, paint) for table in (CROWN_JEWELS, MORE_WINNERS)
        for race, rows in table.items() for year, name, number, paint in rows}
CARS.update({("rookie", year, name): (number, paint) for year, name, number, paint in ROOKIES})

# Real Most Popular Drivers whose car's colors couldn't be confirmed: white
# and black on their cards.
PLAIN_POPULAR = {1949, 1957, 1958, 1959, 1966}
