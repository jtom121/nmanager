"""Real careers for the driver documentaries (driver_documentary.py):

FILMS   whole films for drivers who were done before the league started.
BEFORE  what a current driver did through 2026. The league tells the rest.

Everything here happened. Nobody real is quoted about anything real. None of
it is used in a league without real-life history.

A car is (driver, number, year): the paint is the one in the throwback list or
the champions' icons. Races go by the game's names (World 600, National
Series).
"""
from . import legend_cars


def _own(name, number, bg, border, text):
    """A car that isn't in the throwback list."""
    return {"driver": name, "number": str(number), "number_colors": {"bg": bg, "border": border, "text": text}}


def _big(car, number, label):
    return {"kind": "big", "car": car, "number": number, "label": label}


def _climb(car, a, b, note, down=False):
    return {"kind": "climb", "car": car, "from": a, "to": b, "note": note, "down": down}


def _wins(car, *tracks):
    return {"kind": "wins", "rows": [(car, t) for t in tracks]}


def _years(first, values, label, gold=(1,), wins=False):
    return {"kind": "years", "first": first, "values": values, "label": label, "gold": list(gold), "wins": wins}


def _pair(a, b, note):
    return {"kind": "feud", "cars": [a, b], "note": note}


def _two(a, b):
    return {"kind": "two", "sides": [{"car": c, "label": t, "rows": [{"n": n, "text": x} for n, x in rows]} for c, t, rows in (a, b)]}


def _film(year, title, years, faces, chapters, numbers):
    return {"year": year, "title": title, "subtitle": years, "faces": faces, "numbers": numbers,
            "chapters": [{"title": t, "art": art, "paragraphs": list(paras)} for t, art, *paras in chapters]}


POINTS = "Where he finished in points"

G24, G24b, G15 = ("Jeff Gordon", 24, 1998), ("Jeff Gordon", 24, 2001), ("Jeff Gordon", 24, 2015)
J48, J48b, J48c = ("Jimmie Johnson", 48, 2002), ("Jimmie Johnson", 48, 2010), ("Jimmie Johnson", 48, 2016)
E8, E88 = ("Dale Earnhardt Jr.", 8, 2000), ("Dale Earnhardt Jr.", 88, 2014)
H29, H29b, H4, H4b = ("Kevin Harvick", 29, 2001), ("Kevin Harvick", 29, 2006), ("Kevin Harvick", 4, 2014), ("Kevin Harvick", 4, 2020)
S20, S14 = ("Tony Stewart", 20, 2002), ("Tony Stewart", 14, 2011)
B07, B15, B14 = ("Clint Bowyer", "07", 2006), ("Clint Bowyer", 15, 2012), ("Clint Bowyer", 14, 2018)
F50, F60, F16, F16b = ("Greg Biffle", 50, 2000), ("Greg Biffle", 60, 2002), ("Greg Biffle", 16, 2003), ("Greg Biffle", 16, 2008)
K17, K17b, K20 = ("Matt Kenseth", 17, 2003), ("Matt Kenseth", 17, 2012), ("Matt Kenseth", 20, 2015)
C99, C99b, C19 = ("Carl Edwards", 99, 2008), ("Carl Edwards", 99, 2011), ("Carl Edwards", 19, 2016)
T8, T56, T78, T19 = ("Martin Truex Jr.", 8, 2004), ("Martin Truex Jr.", 56, 2010), ("Martin Truex Jr.", 78, 2017), ("Martin Truex Jr.", 19, 2024)
U97, U2, U41, U1 = ("Kurt Busch", 97, 2004), ("Kurt Busch", 2, 2006), ("Kurt Busch", 41, 2017), ("Kurt Busch", 1, 2019)
Y5, Y18, Y18b, Y8, Y8b = ("Kyle Busch", 5, 2006), ("Kyle Busch", 18, 2015), ("Kyle Busch", 18, 2019), ("Kyle Busch", 8, 2023), ("Kyle Busch", 8, 2026)
N12, N12b, N39, N31, N6 = ("Ryan Newman", 12, 2003), ("Ryan Newman", 12, 2008), ("Ryan Newman", 39, 2009), ("Ryan Newman", 31, 2014), ("Ryan Newman", 6, 2020)

FILMS = {
    "Jeff Gordon": _film(2016, "The 24", "1992 to 2016 · 93 wins, 4 championships", [G24, G24b, G15], [
        ("Nobody noticed", _big(G24, "31st", "in his first race"),
         "Jeff Gordon ran his first Cup race at Atlanta in November of 1992 and finished 31st. It was Richard Petty's last race, and Alan Kulwicki won the championship that day, so not many people were looking at Gordon.",
         "He went full-time the next year in the #24 for Hendrick Motorsports. He was the Rookie of the Year and finished 14th in points, but he didn't win a race.",
         "That came in 1994, at the World 600. A few months later, NASCAR raced at Indianapolis for the first time, and Gordon won that one too. He'd just turned 23."),
        ("Four-time champ", _years(1993, [14, 8, 1, 2, 1, 1, 6, 9, 1, 4, 4, 3, 11, 6, 2, 7, 3, 9, 8, 10, 6, 6, 3], POINTS),
         "Gordon won seven races and his first championship in 1995. He won ten races in 1996 and finished second to his own teammate, Terry Labonte.",
         "He won ten more in 1997, and that time it got him the championship. In 1998, he won 13 and got another one.",
         "He won six races in 2001 and beat Tony Stewart by 349 points for the fourth one, so the last few weeks weren't too stressful."),
        ("A little of everything", _wins(G24, "Daytona", "Darlington", "Indianapolis", "Sonoma", "Watkins Glen"),
         "Gordon won the Daytona 500 in 1997, 1999 and 2005. He won the Brickyard 400 five times. He also won nine races on road courses, and nobody else has won more.",
         "In 1997, when he was 26, he won the Daytona 500, the World 600 and the Southern 500 and got a million dollar bonus for it.",
         "A lot of fans booed him anyway. He heard it for most of the '90s, and it got louder every time he won, so it was pretty loud."),
        ("One short of five", _pair(G24b, J48b, "The two Hendrick cars in 2007"),
         "Gordon won six races in 2007 and finished in the top ten in 30 of the 36.",
         "Jimmie Johnson won ten and beat him for the championship by 77 points. Gordon had helped bring Johnson to Hendrick in the first place, and he was part owner of Johnson's car.",
         "He never got a fifth one. In 2014, he missed the final race of the championship by a point. The week before that, he was in a brawl with Brad Keselowski on pit road at Texas."),
        ("One more at Martinsville", _climb(G15, "93", "6th", "Last win and last full-time race"),
         "Gordon said 2015 would be his last season. He went most of it without a win. Then he won at Martinsville with three weeks left, the 93rd win of his career, and it put him in the final four at Homestead.",
         "He finished sixth there and third in points. It was his 797th start in a row, so he went 23 seasons without missing one.",
         "He was back the next summer. Dale Earnhardt Jr. was out with a concussion, and Gordon drove his car for eight races. The last one was at Martinsville, and he finished sixth. He went into the Hall of Fame in 2019 and helps run Hendrick Motorsports now."),
    ], [("Team", "Hendrick Motorsports"), ("Starts", "805"), ("Wins", "93"), ("Top 10s", "477"), ("Poles", "81"), ("Championships", "4 (1995, 1997, 1998, 2001)"), ("Hall of Fame", "Class of 2019")]),

    "Jimmie Johnson": _film(2027, "Five in a row, then two more", "2001 to 2027 · 83 wins, 7 championships", [J48, J48b, J48c], [
        ("From the desert", _big(J48, "13", "races to get his first win"),
         "Jimmie Johnson is from El Cajon, California. He raced motorcycles when he was four and off-road trucks after that, so he spent a lot of time in the dirt.",
         "Hendrick Motorsports put him in the #48 in 2002. He'd only won one National Series race, and people wondered what they saw in him.",
         "He won at California in his 13th start. He won two more that year, both of them at Dover, and finished fifth in points."),
        ("Eight points short", _big(J48, "8", "points short in 2004"),
         "Johnson finished second in points in 2003, 90 behind Matt Kenseth.",
         "He got a lot closer in 2004. He won eight races, including four in the Chase, and Kurt Busch still beat him by eight points.",
         "He was fifth in 2005. By then, he'd finished in the top five four years in a row, and people were starting to ask when it was going to happen."),
        ("Five in a row", _years(2002, [5, 2, 2, 5, 1, 1, 1, 1, 1, 6, 3, 1, 11, 10, 1, 10, 14, 18, 18], POINTS),
         "It happened in 2006. Johnson won the Daytona 500 to start the year and the championship to finish it.",
         "Then he won it again. He won ten races in 2007, seven in 2008 and seven more in 2009. Cale Yarborough was the only other driver who'd ever won three championships in a row, and Johnson had four.",
         "The fifth was the hard one. Denny Hamlin was 15 points ahead of him going into the last race of 2010. Johnson finished second at Homestead and beat him by 39."),
        ("Six and seven", _wins(J48c, "Daytona", "Martinsville", "Pocono", "Daytona", "Dover", "Texas"),
         "The streak ended in 2011, when he finished sixth. In 2013, he won both races at Daytona, including another Daytona 500, and beat Matt Kenseth by 19 points for the sixth championship.",
         "He started 2016's last race from the back because the car failed inspection. Most of the night, he wasn't the one people were watching.",
         "Carl Edwards crashed with ten laps to go, and Johnson got the lead on the last restart. He won the race and his seventh championship. Only Richard Petty and Dale Earnhardt had that many."),
        ("The new job", _big(J48c, "83", "wins, the last one at Dover in 2017"),
         "Johnson won his 83rd and last race at Dover in June of 2017. He went three and a half years without another win and stopped racing full-time after 2020.",
         "He tried IndyCar for two years and finished as high as sixth, at Texas. Then he bought into a Cup team that's now called Legacy Motor Club, and he owns most of it these days.",
         "The owner still gets to drive sometimes. He ran the Daytona 500 in 2025 and finished third. He was 49, and he'd been in the Hall of Fame for a year."),
    ], [("Teams", "Hendrick Motorsports, Legacy Motor Club"), ("Wins", "83"), ("Top 10s", "375"), ("Poles", "36"), ("Championships", "7 (2006 to 2010, 2013, 2016)"), ("Daytona 500s", "2 (2006, 2013)"), ("Hall of Fame", "Class of 2024")]),

    "Dale Earnhardt Jr.": _film(2017, "Everybody's favorite", "1999 to 2017 · 26 wins, two Daytona 500s", [E8, E88], [
        ("Back to back on Saturdays", _big(E8, "12", "races to get his first win"),
         "Dale Earnhardt Jr. is from Kannapolis, North Carolina. His father won seven championships, and his grandfather raced too, so everybody had a pretty good idea of what he was going to do for a living.",
         "He won the National Series championship in 1998 and again in 1999. In 2000, he went to the Cup Series full-time in the red #8.",
         "He won at Texas that spring, in his 12th start. He won at Richmond a month later and then won the All-Star Race. No rookie had ever done that."),
        ("Back to Daytona", _wins(E8, "Daytona", "Dover", "Talladega"),
         "His father died in a crash on the last lap of the 2001 Daytona 500. Dale Jr. finished second in that race. He was at the track in Rockingham the next week, and he kept racing all year.",
         "NASCAR went back to Daytona in July. He was sixth with a few laps left, got to the front and won it.",
         "He won twice more that season. After the one at Dover, which was NASCAR's first race since September 11th, he carried an American flag out the window on the way around."),
        ("Good at Talladega", _years(2000, [16, 8, 11, 3, 5, 19, 5, 16, 12, 25, 21, 7, 12, 5, 8, 12, 32, 21], POINTS, (3,)),
         "Earnhardt won four races in a row at Talladega, from the fall of 2001 to the spring of 2003. He finished third in points that year, which was the best he ever did.",
         "He had a better season in 2004. He won the Daytona 500 and five more races, but he swore on TV after one of them, and NASCAR took 25 points away.",
         "He finished fifth in points. He'd have needed a lot more than 25, but he got asked about it for a while anyway."),
        ("143 races", _big(E88, "143", "races between wins"),
         "He left his family's team and went to Hendrick Motorsports in 2008 to drive the #88. He won at Michigan that June.",
         "Then he didn't win for four years. He finished 25th in points in 2009 and 21st in 2010. The fans voted him Most Popular Driver both times.",
         "It ended at Michigan, the same place it started. He led 95 laps there in June of 2012 and won by more than five seconds."),
        ("The good years at the end", _wins(E88, "Daytona", "Pocono", "Pocono", "Martinsville"),
         "Earnhardt won the Daytona 500 again in 2014. He won both races at Pocono that summer, and in the fall, he finally got to take home a grandfather clock from Martinsville.",
         "He missed the second half of 2016 with a concussion. He came back for one more season and finished 25th at Homestead in his last race. The fans voted him Most Popular Driver for the 15th year in a row.",
         "He went into the Hall of Fame in 2021. He's on TV now, and he and his sister Kelley own JR Motorsports."),
    ], [("Teams", "Dale Earnhardt, Inc., Hendrick Motorsports"), ("Starts", "631"), ("Wins", "26"), ("Top 10s", "260"), ("Poles", "15"), ("Daytona 500s", "2 (2004, 2014)"), ("Most Popular Driver", "15 times (2003 to 2017)"), ("Hall of Fame", "Class of 2021")]),

    "Kevin Harvick": _film(2023, "Nine at Phoenix", "2001 to 2023 · 60 wins, 1 championship", [H29, H4, H4b], [
        ("Two jobs and a trophy", _big(H29, ".006", "seconds, Atlanta, 2001"),
         "Kevin Harvick was going to spend 2001 in the National Series. Then Dale Earnhardt died in the Daytona 500, and Richard Childress asked Harvick to drive the car, which was painted white and had a new number, 29. He had a week to get ready.",
         "His third race was at Atlanta. He beat Jeff Gordon to the line by .006 seconds.",
         "Harvick was the Rookie of the Year and finished ninth in points. He also won the National Series championship that season, because he never stopped doing the other job."),
        ("Daytona and another title", _big(H29b, ".020", "seconds, Daytona 500, 2007"),
         "Harvick got into it with a lot of people early on. In 2002, NASCAR dropped the hammer on him for something he did in a truck race, and he had to sit out the Cup race at Martinsville the next day.",
         "He won the Brickyard 400 in 2003, and in 2006, he won five races and finished fourth in points. He won another National Series championship that year, too, because he liked to stay busy.",
         "The Daytona 500 in 2007 was almost as close as Atlanta. Harvick got a push on the outside on the last lap and beat Mark Martin by .020 seconds. Cars were wrecking behind them the whole way to the line."),
        ("Third again", _years(2007, [10, 4, 19, 3, 3, 8, 3, 1, 2, 8, 3, 3, 3, 5, 5, 15, 13], POINTS),
         "Harvick finished third in points in 2010. He finished third in 2011 and third in 2013.",
         "He won the World 600 twice in there. The first time, Dale Earnhardt Jr. was leading and ran out of gas on the last lap. Somebody had to win it.",
         "After 13 seasons with Richard Childress, he left. Stewart-Haas Racing had a new car for him, the #4."),
        ("One point was enough", _wins(H4, "Phoenix", "Darlington", "Charlotte", "Phoenix", "Homestead"),
         "He won in his second race with the new team. By the fall of 2014, the championship had a new format, and Harvick had to win at Phoenix to make the last round. He did.",
         "Four drivers went to Homestead with a chance. Whoever finished highest would get the championship, and Harvick won the race.",
         "Ryan Newman finished second, so Harvick got his first championship by a point. He was 38."),
        ("Nine wins, no title", _years(2014, [5, 3, 4, 2, 8, 4, 9, 0, 2, 0], "Wins by season with the #4", (9,), True),
         "Harvick won eight races in 2018 and finished third in points. By then, he was used to it.",
         "In 2020, he won nine, more than anybody. He went to Martinsville with a big lead on the cutoff, finished 17th and missed the final four by eight points.",
         "He finished fifth. He won more races that year than Chase Elliott and Joey Logano put together. Elliott got the championship."),
        ("The last one at Phoenix", _big(H4b, "9", "wins at Phoenix"),
         "Harvick went 65 races without a win after that. He won at Michigan in August of 2022 and then won again the next week at Richmond, for the 60th and last time.",
         "He won nine times at Phoenix, more than anybody, and that's where he ran his last race in 2023. He finished seventh.",
         "He was in the TV booth the next year, telling people how he would have done it."),
    ], [("Teams", "Richard Childress Racing, Stewart-Haas Racing"), ("Starts", "826"), ("Wins", "60"), ("Top 10s", "444"), ("Poles", "31"), ("Championships", "1 (2014)"), ("Best track", "Phoenix (9 wins)")]),

    "Tony Stewart": _film(2016, "The boss drives too", "1999 to 2016 · 49 wins, 3 championships", [S20, S14], [
        ("A champion in everything else", _wins(S20, "Richmond", "Phoenix", "Homestead"),
         "Tony Stewart is from Columbus, Indiana. In 1995, he won three USAC championships in the same year, in midgets, sprint cars and Silver Crown cars. Then he won an IndyCar championship in 1997.",
         "Joe Gibbs Racing gave him the #20 in 1999. He won three races, finished fourth in points and was the Rookie of the Year.",
         "He also ran the Indianapolis 500 and the World 600 on the same day that May, and then he did it again in 2001. That time, he finished sixth and third and ran all 1,100 miles."),
        ("Two titles in the 20", _years(1999, [4, 6, 2, 1, 7, 6, 1, 11, 6, 9, 6, 7, 1, 9, 29, 25, 28, 15], POINTS),
         "Stewart finished last in the Daytona 500 in 2002. He was the champion nine months later.",
         "He won five races in seven weeks in the summer of 2005. He started climbing the fence after he won. He was 34, and he said he was getting a little heavy to keep doing it.",
         "One of them was the Brickyard 400. He grew up less than an hour from the place and had wanted to win there his whole life. He got the championship that fall too."),
        ("Half a team", _climb(("Tony Stewart", 14, 2009), "0", "4", "Wins for the team, before 2009 and in 2009"),
         "Gene Haas had a Cup team that had never won a race. In 2009, he gave Stewart half of it. All Stewart had to do was leave one of the best teams in the garage.",
         "They called it Stewart-Haas Racing. He put A.J. Foyt's old number, 14, on his car and hired Ryan Newman to drive the other car.",
         "Stewart won at Pocono in June and had four wins by the end of the year. He finished sixth in points. Newman was ninth."),
        ("The boss wins it all", _wins(S14, "Chicagoland", "New Hampshire", "Martinsville", "Texas", "Homestead"),
         "Stewart didn't win a race in the first 26 weeks of 2011. He told people that he didn't think his team belonged in the Chase.",
         "Then the Chase started and he won the first two races. He won at Martinsville and Texas after that, and he and Carl Edwards went to Homestead three points apart.",
         "Stewart won the race and Edwards finished second. They ended up tied, and Stewart had five wins to Edwards' one, so he got the championship. No owner had won it in his own car since Alan Kulwicki in 1992."),
        ("Hurt twice", _big(S14, "49th", "and last win, Sonoma, 2016"),
         "He broke his leg in a sprint car crash in August of 2013 and missed the rest of the season. He didn't win in 2014 or 2015.",
         "His last season was 2016, and he missed the first eight races because he'd broken his back in a dune buggy.",
         "He got his last win that June at Sonoma, where he and Denny Hamlin traded the lead twice on the last lap and Stewart got it back in the last corner. He finished 22nd at Homestead in his last race."),
        ("One he didn't have to drive for", _two((S20, "As a driver", [("18", "seasons"), ("3", "championships")]), (S14, "As an owner", [("16", "seasons"), ("2", "championships")])),
         "Stewart-Haas won another championship in 2014, when Kevin Harvick joined the team and won it in his first year. That gave Stewart one as an owner that he didn't have to drive for.",
         "The team ran as many as four cars and lasted until the end of 2024. Stewart and Haas sold most of the charters and closed it, and Haas kept one car for himself.",
         "Stewart went into the Hall of Fame in 2020 and then took up drag racing. He was the Top Fuel Rookie of the Year in 2024, at 53. The next year, he won the regular season championship."),
    ], [("Teams", "Joe Gibbs Racing, Stewart-Haas Racing"), ("Starts", "618"), ("Wins", "49"), ("Top 10s", "308"), ("Poles", "15"), ("Championships", "3 (2002, 2005, 2011)"), ("Championships as an owner", "2 (2011, 2014)"), ("Hall of Fame", "Class of 2020")]),

    "Clint Bowyer": _film(2020, "Upside down and on fire", "2005 to 2020 · 10 wins", [B07, B15, B14], [
        ("That's one way to finish", _big(B07, "18th", "in the 2007 Daytona 500"),
         "Clint Bowyer is from Emporia, Kansas. Richard Childress hired him, and he finished 17th in points in 2006, his first full season.",
         "The next year started with the Daytona 500. There was a big wreck coming to the finish line, and Bowyer crossed it upside down and on fire.",
         "He finished 18th. His teammate, Kevin Harvick, won the race. Bowyer climbed out and was fine."),
        ("Third on Sundays, first on Saturdays", _climb(B07, "12th", "3rd", "In points, start and end of the 2007 Chase"),
         "Bowyer didn't have a win when he made the Chase in 2007. He was the last one in. Then he won the first race, at New Hampshire, in his 64th start.",
         "He finished third in points. The only two in front of him were Jimmie Johnson and Jeff Gordon, who won 16 races between them.",
         "In 2008, he won the National Series championship by 21 points over Carl Edwards. He was fifth in the Cup Series that year, too."),
        ("The 15 comes up short", _wins(B15, "Sonoma", "Richmond", "Charlotte"),
         "Bowyer won the first race of the Chase again in 2010. NASCAR looked at the car afterward, didn't like it and took 150 points away. He went from second to 12th.",
         "He went to Michael Waltrip Racing in 2012. Bowyer won three races that year, which was one more than the team had ever won before he got there.",
         "He finished second in points, 39 behind Brad Keselowski. It was the closest he ever got."),
        ("A long way to run", _pair(B15, ("Jeff Gordon", 24, 2014), "Phoenix, November 2012"),
         "Rubbin's racing in NASCAR, but sometimes, it goes a bit too far. Jeff Gordon thought Bowyer had wrecked him at Phoenix, so he waited for Bowyer to come back around and put him in the wall.",
         "The crews got into it in the garage. Bowyer climbed out of his car and ran all the way from pit road to Gordon's hauler. The cameras followed him the whole way.",
         "The next fall, Bowyer spun by himself at Richmond with a few laps to go. NASCAR decided that his team was trying to help Martin Truex Jr. get into the Chase, and the whole team was penalized for it."),
        ("190 races", _climb(B14, "190", "1st", "Races without a win, then Martinsville, 2018"),
         "The team closed after 2015. Bowyer finished 27th in points for a smaller one in 2016, and then he got the #14 when Tony Stewart retired.",
         "He won at Martinsville in March of 2018, 190 races after the last one. Snow had pushed the race to a Monday, so a lot of people were at work when it happened.",
         "He won again at Michigan that summer. His last race was at Phoenix in 2020, and he finished 14th. He went to the TV booth after that, which surprised nobody who'd ever talked to him."),
    ], [("Teams", "Richard Childress Racing, Michael Waltrip Racing, HScott Motorsports, Stewart-Haas Racing"), ("Starts", "541"), ("Wins", "10"), ("Top 10s", "226"), ("Poles", "4"), ("Best points finish", "2nd (2012)"), ("National Series Champion", "2008")]),

    "Greg Biffle": _film(2016, "Two out of three", "2002 to 2022 · 19 wins", [F50, F60, F16, F16b], [
        ("Two out of three", _two((F50, "In the Truck Series", [("5", "wins in 2000"), ("1", "championship")]), (F60, "In the National Series", [("4", "wins in 2002"), ("1", "championship")])),
         "Greg Biffle grew up in Camas, Washington, which isn't where most NASCAR drivers come from. Jack Roush hired him to race trucks in 1998.",
         "He won the Truck Series championship in 2000. He moved up to the National Series and won that championship in 2002.",
         "Nobody had ever won all three of NASCAR's national championships. Biffle only needed one more, so he went to the Cup Series."),
        ("Daytona in July", _big(F16, "1st", "at Daytona, July 2003"),
         "He started driving the #16 in 2003 and stayed in it for 14 seasons.",
         "His first win came in July of his rookie year, at Daytona. Everybody else had to stop for gas at the end, and Biffle's team thought he could make it. He did.",
         "He won two more in 2004. One of them was the last race of the season, at Homestead."),
        ("35 points short", _years(2003, [20, 17, 2, 13, 14, 3, 7, 6, 16, 5, 9, 14, 20, 23], POINTS, (2,)),
         "Biffle won six races in 2005. No one else won more than five.",
         "One of them was the Southern 500. Another was Homestead again, in the last race of the year. Tony Stewart finished 15th that night, and that was good enough for Stewart.",
         "Biffle and Carl Edwards tied for second, 35 points back. He never got any closer to the third championship."),
        ("Always around", _wins(F16b, "Darlington", "Homestead", "Kansas", "New Hampshire", "Dover", "Michigan"),
         "He won the Southern 500 again in 2006, and he won at Homestead for the third straight year.",
         "In 2008, he won the first two races of the Chase, at New Hampshire and Dover. He finished third in points. He made the Chase six times in all.",
         "He was good at Michigan, where Ford and Jack Roush always wanted to win. He won there four times. The last one was in 2013, and it was the last win of his career."),
        ("After racing", {"kind": "car", "car": F16b},
         "Biffle left the #16 after 2016. He came back for a few races in 2022, and that included the Daytona 500.",
         "In 2024, Hurricane Helene flooded the mountains of North Carolina and washed out a lot of the roads. Biffle flew his own helicopter in day after day with food and supplies and helped bring people out.",
         "On December 18th, 2025, Biffle passed away in a plane crash in Statesville, North Carolina, at 55. NASCAR also lost his wife, Cristina, his two children and three others that day.",
         "He won 19 Cup races and two championships, and a lot of people will remember him just as much for how he helped people after that storm. He is missed."),
    ], [("Team", "Roush Fenway Racing"), ("Starts", "515"), ("Wins", "19"), ("Top 10s", "175"), ("Poles", "13"), ("Truck Series Champion", "2000"), ("National Series Champion", "2002")]),

    "Matt Kenseth": _film(2020, "One win was plenty", "1998 to 2020 · 39 wins, 1 championship", [K17, K17b, K20], [
        ("Filling in", _climb(K17, "6th", "1st", "First race, 1998, and the World 600, 2000"),
         "Matt Kenseth is from Cambridge, Wisconsin. His first Cup race was at Dover in 1998, and it was only because Bill Elliott couldn't be there. He finished sixth.",
         "He went full-time for Jack Roush in the #17 in 2000. He was the first rookie to ever win the World 600.",
         "Dale Earnhardt Jr. was a rookie that season too, and he got most of the attention. Kenseth beat him for Rookie of the Year."),
        ("One win, one title", _years(2000, [14, 13, 8, 1, 8, 7, 2, 4, 11, 14, 5, 4, 7, 2, 7, 15, 5, 7], POINTS),
         "Kenseth won five races in 2002, more than anybody, and finished eighth in points.",
         "In 2003, he won one, at Las Vegas in the third week. He took the points lead a week later and kept it for the rest of the season. He won the championship by 90 points.",
         "Ryan Newman won eight races that year and finished sixth. The next season, NASCAR had a new way of picking the champion called the Chase. Nobody said it was because of Kenseth, but he's heard about it."),
        ("Daytona on a Monday night", _big(K17b, "2", "Daytona 500s"),
         "Kenseth won the Daytona 500 in 2009. He passed Elliott Sadler, it started to rain, and they never went back out.",
         "He won it again in 2012. That one was rained out on Sunday and ended after midnight on Monday. In the middle of it, a car hit a jet dryer and set the track on fire, and everybody had to wait two hours.",
         "He'd told the team that he was leaving by the end of that season. He won two more races for them before he went."),
        ("19 points short", _wins(K20, "Las Vegas", "Kansas", "Darlington", "Kentucky", "Bristol", "Chicagoland", "New Hampshire"),
         "Joe Gibbs Racing put him in the #20 in 2013. He won seven races, which was the most he ever won in a season. He was 41.",
         "One of them was the Southern 500. He won the first two races of the Chase as well.",
         "Jimmie Johnson beat him for the championship by 19 points. Kenseth had more wins that time, so it all evened out."),
        ("Kenseth and Logano", _pair(K20, ("Joey Logano", 22, 2018), "Kansas and Martinsville, 2015"),
         "Kenseth needed a win at Kansas in 2015 to stay in the Chase. He was leading with five laps to go when Joey Logano spun him out. Logano won the race.",
         "Two weeks later, Logano was leading at Martinsville. Kenseth was nine laps down, and he drove Logano straight into the wall. The crowd liked it.",
         "NASCAR didn't. They dropped the hammer on him for two races. Logano missed the final four, though."),
        ("Phoenix, and then a few more", _big(K20, "39th", "and last win, Phoenix, 2017"),
         "The team told Kenseth in 2017 that they had somebody younger for the car. He won at Phoenix with one race left on the schedule. He'd gone 51 races without one.",
         "He went home to Wisconsin, but people kept calling. He drove part of 2018 for Jack Roush again. In 2020, he hadn't raced in a year and a half when Chip Ganassi needed a driver, and he finished second in the Brickyard 400.",
         "That was his last season. He went into the Hall of Fame in 2023."),
    ], [("Teams", "Roush Fenway Racing, Joe Gibbs Racing, Chip Ganassi Racing"), ("Starts", "697"), ("Wins", "39"), ("Top 10s", "331"), ("Poles", "20"), ("Championships", "1 (2003)"), ("Daytona 500s", "2 (2009, 2012)"), ("Hall of Fame", "Class of 2023")]),

    "Carl Edwards": _film(2016, "Tied for first", "2004 to 2016 · 28 wins", [C99, C99b, C19], [
        ("Business cards", _big(("Carl Edwards", 60, 2007), "1", "business card that worked"),
         "Carl Edwards is from Columbia, Missouri. He was a substitute teacher who raced on the weekends, and he handed out business cards that said he was looking for a ride.",
         "It worked. Jack Roush hired him to race trucks in 2003, and he was in the Cup Series by the end of 2004.",
         "In March of 2005, he got his first National Series win at Atlanta on a Saturday. The next day, he beat Jimmie Johnson by .02 seconds for his first Cup win. He did a backflip off the car both times."),
        ("First on Saturdays, second on Sundays", _years(2005, [3, 12, 9, 2, 11, 4, 2, 15, 13, 9, 5, 4], POINTS, (2,)),
         "Edwards won four races in 2005 and finished third in points. He tied Greg Biffle for second, but Biffle had more wins.",
         "In 2008, he won nine races, including three of the last four. Jimmie Johnson won the championship by 69 points.",
         "He also won the National Series championship in 2007. He ran both schedules for years, so he didn't get many Saturdays off."),
        ("He jogged the rest", _pair(C99, ("Brad Keselowski", "09", 2009), "Talladega, April 2009"),
         "Edwards was leading at Talladega in April of 2009 with the finish line in sight. He moved down to block Brad Keselowski, and Keselowski didn't lift.",
         "Edwards' car went up into the fence and came back down on the track. It was a scary wreck, and some fans were hurt by the pieces.",
         "He climbed out of what was left of it. Then he jogged down the track and across the finish line. It didn't count, but it was a nice touch."),
        ("A tie for first", _pair(C99b, ("Tony Stewart", 14, 2011), "Homestead, November 2011"),
         "Edwards only won one race in 2011, but he finished well almost every week. He averaged better than fifth in the Chase.",
         "He had a three-point lead on Tony Stewart going into the last race. He won the pole and led the most laps. Stewart won the race, and Edwards finished second.",
         "NASCAR had never had a tie for the championship before. It came down to who had more wins, and Stewart had five."),
        ("Ten laps from the title", _big(C19, "10", "laps from the end of the 2016 season"),
         "He went to Joe Gibbs Racing in 2015 and drove the #19. He won the World 600 and the Southern 500 that year.",
         "In 2016, he won at Texas to get to the final four. He was in front of the other three with ten laps to go when the race restarted. He tried to block Joey Logano and crashed.",
         "On his way out, he stopped at Logano's pit box and told the crew it wasn't their driver's fault."),
        ("Back to Missouri", {"kind": "car", "car": C19},
         "Nobody saw it coming when Edwards said in January of 2017 that he was done. He was 37 and healthy, and he had one of the best cars in the garage.",
         "He said he was happy with what he'd done and wanted to spend his time on other things. Then he went home to Missouri, and people didn't hear much from him for years.",
         "He went into the Hall of Fame in 2025. He's on TV for some of the races now. As far as anybody knows, he can still do the backflip."),
    ], [("Teams", "Roush Fenway Racing, Joe Gibbs Racing"), ("Starts", "445"), ("Wins", "28"), ("Top 10s", "220"), ("Poles", "22"), ("Best points finish", "2nd (2008, 2011)"), ("National Series Champion", "2007"), ("Hall of Fame", "Class of 2025")]),

    "Martin Truex Jr.": _film(2025, "The team from Colorado", "2004 to 2025 · 34 wins, 1 championship", [T8, T56, T78, T19], [
        ("Two titles on the way up", _wins(T8, "2004", "2005"),
         "Martin Truex Jr. is from Mayetta, New Jersey. His family is in the clam business, and his dad raced too.",
         "He won the National Series championship in 2004 and again in 2005. That got him a full-time Cup ride in the #1 the next year.",
         "He won at Dover in 2007, not that far from home, and finished 11th in points. It looked like there'd be a lot more of those."),
        ("218 races", _big(T56, "218", "races between wins"),
         "There weren't. Truex went six years without winning again. He finished 23rd in points one year and 22nd the next.",
         "By then, he was driving the #56 for Michael Waltrip Racing. He won at Sonoma in June of 2013 by eight seconds.",
         "He'd never done much on road courses before that. He got good at them later."),
        ("A bad week", _climb(T78, "24th", "4th", "In points, 2014 and 2015"),
         "That September, Truex made the Chase at Richmond. It lasted two days. NASCAR said his team had messed with the finish of the race to get him in and took him back out.",
         "His sponsor left and his car went with it. The best thing he could find was the #78 at Furniture Row Racing, a one-car team in Denver, about 1,500 miles from everybody else.",
         "He finished 24th in 2014. The year after that, he won at Pocono and made it to the final four. The team had never been that good before, and neither had he."),
        ("On top in 2017", _years(2014, [24, 4, 11, 1, 2, 2, 7, 2, 17, 11, 10], POINTS),
         "Truex led 392 of the 400 laps in the World 600 in 2016. Nobody has ever led more miles in a NASCAR race.",
         "He won eight races in 2017 and 19 stages. He needed to beat Kyle Busch at Homestead for the championship, and he held him off for the last 20 laps.",
         "The trophy went to Denver, which was a first."),
        ("Second, three times", _wins(T19, "Richmond", "Dover", "Charlotte", "Sonoma", "Las Vegas", "Richmond", "Martinsville"),
         "He almost won it again in 2018, but Joey Logano passed him with 12 laps left at Homestead. Furniture Row Racing had already said that it was closing, and that was the last night.",
         "He went to Joe Gibbs Racing and drove the #19 for six seasons. He won seven races in 2019 and finished second in points. He was second in 2021 too, so that's three times.",
         "The last of his 34 wins was at New Hampshire in 2023. He started on the pole in his last full-time race, at Phoenix in 2024, and finished 17th. He ran the Daytona 500 the next year in a #56 and got caught in a wreck."),
    ], [("Teams", "Dale Earnhardt, Inc., Michael Waltrip Racing, Furniture Row Racing, Joe Gibbs Racing"), ("Starts", "694"), ("Wins", "34"), ("Top 10s", "291"), ("Poles", "25"), ("Championships", "1 (2017)"), ("National Series Champion", "2004, 2005")]),

    "Kurt Busch": _film(2022, "Winning everywhere he went", "2000 to 2022 · 34 wins, 1 championship", [U97, U2, U41, U1], [
        (".002 seconds", _big(U97, ".002", "seconds, Darlington, 2003"),
         "Kurt Busch is from Las Vegas. He finished second in the Truck Series as a rookie in 2000, and Jack Roush moved him straight to the Cup Series.",
         "His first win was at Bristol in 2002. He won three more that year and finished third in points.",
         "The one people remember is a race he lost. He and Ricky Craven beat on each other for the last two laps at Darlington in 2003, and they were stuck together when they crossed the line. Craven won by .002 seconds."),
        ("The wheel came off, and he won it anyway", _climb(U97, "5th", "1st", "At Homestead, and in points, 2004"),
         "NASCAR had the first Chase in 2004, and five drivers still had a shot at the championship in the last race.",
         "Busch's right front wheel came off on lap 93 and rolled down the track by itself. He was already headed for pit road, so he barely missed the wall and only lost a little time.",
         "He got back up to fifth. That was enough to beat Jimmie Johnson by eight points."),
        ("Second in the 500", _years(2001, [27, 3, 11, 1, 10, 16, 7, 18, 4, 11, 11, 25, 10, 12, 8, 7, 14, 7, 13, 10, 11, 30], POINTS),
         "Jack Roush sat him down for the last two races of 2005 after he got pulled over near the track in Phoenix. He went to Penske the next year and drove the #2.",
         "He won ten races there. He also lost a big one on purpose, sort of. He pushed his teammate, Ryan Newman, to the win in the 2008 Daytona 500 and finished second.",
         "Busch yelled on the radio a lot, and at some other people. He and the team split up after 2011."),
        ("Whatever was open", {"kind": "wins", "rows": [(("Kurt Busch", 51, 2012), "2012"), (("Martin Truex Jr.", 78, 2016), "2013"), (U41, "2014 to 2018")]},
         "He finished 25th in points in 2012 with a small team called Phoenix Racing. He took the #78 at Furniture Row Racing the year after, and it was the first one-car team to make the Chase.",
         "Stewart-Haas Racing hired him for 2014. That May, he ran the Indianapolis 500 as well and finished sixth, and he'd never raced an IndyCar before.",
         "He won the Daytona 500 in 2017 on his 16th try. Kyle Larson was leading on the last lap and ran out of gas, and Busch only led that one."),
        ("Number 34", _big(U1, "34", "wins for five different teams"),
         "He went to Chip Ganassi's team in 2019 and won at Kentucky. He beat his brother, Kyle, by about half a car.",
         "He went to 23XI Racing in 2022, when the team was a year old, and got his 34th and last win at Kansas.",
         "Two months later, he crashed in qualifying at Pocono and got a concussion. He never raced in the Cup Series again. He made it official in August of 2023, and he's in the Hall of Fame's class of 2026."),
    ], [("Teams", "Roush Racing, Penske, Phoenix Racing, Furniture Row Racing, Stewart-Haas Racing, Chip Ganassi Racing, 23XI Racing"), ("Starts", "776"), ("Wins", "34"), ("Top 10s", "339"), ("Poles", "28"), ("Championships", "1 (2004)"), ("Daytona 500s", "1 (2017)"), ("Hall of Fame", "Class of 2026")]),

    "Kyle Busch": _film(2026, "234", "2004 to 2026 · 63 wins, 2 championships", [Y5, Y18, Y18b, Y8, Y8b], [
        ("Too young for it", _big(Y5, "20", "years old when he won his first race"),
         "Kyle Busch grew up in Las Vegas, and his brother Kurt got to NASCAR first. Kyle was racing trucks at 16 when NASCAR changed the minimum age to 18, and he had to go do something else for a while.",
         "Hendrick Motorsports put him in the #5 in 2005. He won at California that September. He was 20, and nobody that young had ever won a Cup race.",
         "He won four races in three seasons there. Then Dale Earnhardt Jr. became available, and Hendrick let Busch go."),
        ("Booed all the way to a title", _years(2005, [20, 10, 5, 10, 13, 8, 12, 13, 4, 10, 1, 3, 2, 4, 1, 8, 9, 13, 14, 20, 21], POINTS),
         "Joe Gibbs Racing picked him up. In 2008, his first year in the #18, he won eight of the first 22 races and led the points going into the Chase. Then the car broke in each of the first two weeks of it, and that was about it. He finished tenth.",
         "He won the National Series championship in 2009. The fans had started booing him by then, and he'd take a bow for them after he won.",
         "It took him a few more years to get the Cup Series to cooperate. He won at least one race every season, though. He did that 19 years in a row, and nobody else ever has."),
        ("Eleven races late, first anyway", _climb(Y18, "11", "1st", "Races missed, and where he finished in points, 2015"),
         "Busch hit a concrete wall in the National Series race at Daytona in 2015, the day before the Daytona 500. He broke his right leg and his left foot.",
         "He missed the first 11 races of the season. NASCAR said he could still make the Chase if he won a race and got into the top 30 in points. He won at Sonoma in June. Then he won three of the next four.",
         "He won at Homestead in November, too, and that got him the championship after running 25 of the 36 races."),
        ("Title number two", _years(2015, [5, 4, 5, 8, 5, 1, 2, 1, 3], "Wins by season", (8,), True),
         "Busch made the final four in each of the next four seasons. He finished third, second and fourth.",
         "He won eight races in 2018. One was the World 600, and he led 377 of the 400 laps. He'd won at every track on the schedule by the end of that night.",
         "In 2019, he hadn't won since June when they got to Homestead. He won there and got his second championship."),
        ("234", _two((Y18b, "In the Cup Series", [("63", "wins"), ("2", "championships")]), (("Kyle Busch", 18, 2009), "In the other two", [("171", "wins"), ("1", "championship")])),
         "Busch raced whatever they'd let him race. He won 102 times in the National Series and 69 times in the Truck Series. Nobody has won more in either one.",
         "Put it all together and that's 234 wins. He owned a truck team for a while, too, and a lot of drivers in this league came through it.",
         "He went to Richard Childress Racing in 2023 and drove the #8. He won in his second race with the team and won twice more that year. The last one was at Gateway."),
        ("2026", {"kind": "car", "car": Y8b},
         "Busch hadn't won a Cup race in almost three years going into May of 2026. He finished eighth at Watkins Glen on May 10th. That Friday, he won the truck race at Dover.",
         "He became ill the next week, and on May 21st, he passed away in Charlotte at 41. He left behind his wife, Samantha, and their two children, along with a whole lot of people in the garage who loved racing with him.",
         "At the end of the season, the fans voted him the Most Popular Driver. Plenty of them had booed him over the years, and they knew how good he was the whole time. There won't be another one like him."),
    ], [("Teams", "Hendrick Motorsports, Joe Gibbs Racing, Richard Childress Racing"), ("Wins", "63"), ("Top 10s", "395"), ("Poles", "35"), ("Championships", "2 (2015, 2019)"), ("National Series wins", "102"), ("Truck Series wins", "69")]),

    "Ryan Newman": _film(2023, "The engineer", "2000 to 2023 · 18 wins, 51 poles", [N12, N39, N31, N6], [
        ("Homework", _big(N12, "6", "poles as a rookie"),
         "Ryan Newman is from South Bend, Indiana. He got an engineering degree from Purdue in 2001 while he was racing for Penske. He did his homework in the hauler.",
         "He went full-time in the #12 in 2002. He was a rookie, and so was Jimmie Johnson. Newman won six poles, a race at New Hampshire and the All-Star Race.",
         "He finished sixth in points. Johnson finished fifth and won three times, but Newman was the Rookie of the Year."),
        ("Eight wins, sixth place", _wins(N12, "Texas", "Dover", "Chicagoland", "Pocono", "Michigan", "Richmond", "Dover", "Kansas"),
         "Newman won eight races in 2003. Nobody else won more than four.",
         "He won 11 poles, too. When he wasn't in front, though, he had a habit of hitting things or breaking them. He failed to finish seven races.",
         "He was sixth in points again. Matt Kenseth won one race that year and got the championship."),
        ("Penske finally gets one", _pair(N12b, ("Kurt Busch", 2, 2006), "The 2008 Daytona 500"),
         "The wins slowed down after that. Newman had gone 81 races without one when the 2008 season started.",
         "Tony Stewart was leading the Daytona 500 on the last lap, with Newman and his teammate, Kurt Busch, right behind him. Busch pushed Newman right past Stewart.",
         "Roger Penske had already won the Indianapolis 500 14 times, but he'd never won the Daytona 500 until that day."),
        ("One point from the title", _climb(N31, "0", "2nd", "Wins in 2014, and where he finished in points"),
         "He drove the #39 for Tony Stewart's new team for five years. The last win there was the Brickyard 400 in 2013. He won it from the pole, and he'd grown up a couple of hours away.",
         "He went to Richard Childress Racing in 2014 and didn't win a race. He got to Phoenix one spot short of making the final four, so he shoved Kyle Larson out of the way on the last lap and took it.",
         "He finished second at Homestead. If he'd finished one spot better, there would have been a champion with no wins. He lost by a point."),
        ("127 races", _big(N31, "127", "races between wins"),
         "He didn't win in 2015 or 2016 either. By the time they got to Phoenix in March of 2017, it had been 127 races.",
         "There was a caution with five laps left, and everybody in front came in for tires. Newman stayed out. The guys behind him had better tires and not enough time, and he won.",
         "It was the 18th and last win of his career. He went to Jack Roush's team in 2019 to drive the #6 and made the playoffs with it."),
        ("The 2020 Daytona 500", {"kind": "car", "car": N6},
         "Newman was leading the 2020 Daytona 500 on the last lap. Ryan Blaney was pushing him, and Newman's car turned and went into the wall. It flipped over, and Corey LaJoie's car hit it right in the driver's side. It slid across the line on its roof.",
         "He was knocked out, and it took almost 15 minutes to get him out of the car. For about two hours, nobody outside of the hospital knew whether he was alive. Then NASCAR read a statement that said he was in serious condition, but that he was expected to live.",
         "He walked out of the hospital two days later, holding hands with his two daughters. He had a bruise on his brain and no broken bones. NASCAR and the teams went over the wreck and changed the cars because of it."),
        ("Back in the car", _big(N6, "51", "career poles"),
         "Newman missed three races. The season had been shut down for two months by then, so when it started again at Darlington in May, he was in the car. He finished 15th.",
         "He finished 28th in points in 2021, his last full season. He came back and ran eight races in 2023, at 45.",
         "He never did win a championship, but only eight drivers have won more poles than his 51."),
    ], [("Teams", "Penske, Stewart-Haas Racing, Richard Childress Racing, Roush Fenway Racing"), ("Starts", "733"), ("Wins", "18"), ("Top 10s", "268"), ("Poles", "51"), ("Best points finish", "2nd (2014)"), ("Daytona 500s", "1 (2008)")]),
}


# --- Before 2027, for drivers who are still racing ----------------------------
# Here a car can be just the driver: it's the one he had in 2026 (see _car in
# driver_documentary.py).

def _before(*chapters):
    return [{"title": t, "art": art, "paragraphs": list(paras)} for t, art, *paras in chapters]


def _byyear(first, values):
    top = max(values)
    return _years(first, values, "Wins by season", (top,), True)


D11, L22, K2, K6 = ("Denny Hamlin", 11, 2020), ("Joey Logano", 22, 2018), ("Brad Keselowski", 2, 2012), ("Brad Keselowski", 6, 2022)
CE9, WB24, KL42 = ("Chase Elliott", 9, 2020), ("William Byron", 24, 2018), ("Kyle Larson", 42, 2016)
RB12, KL5 = ("Ryan Blaney", 12, 2023), ("Kyle Larson", 5, 2021)

CE24, L20 = ("Chase Elliott", 24, 2016), _own("Joey Logano", 20, *legend_cars.PAINT["orange"])
RB21, CB14 = _own("Ryan Blaney", 21, "#ffffff", "#b51a00", "#a67b01"), _own("Chase Briscoe", 14, *legend_cars.PAINT["red_white"])
SG91, SG88 = ("Shane van Gisbergen", 91, 2023), _own("Shane van Gisbergen", 88, "#16214f", "#c0272d", "#c0272d")

BEFORE = {
    "Denny Hamlin": _before(
        ("A rookie in the Chase", _wins(D11, "Pocono", "Pocono"),
         "Denny Hamlin grew up in Chesterfield, Virginia. Joe Gibbs Racing put him in the #11 near the end of 2005, and he's been there ever since.",
         "He was a rookie in 2006. He won the preseason race at Daytona before he'd ever run the Daytona 500. That summer, he started on the pole for both races at Pocono and won both of them.",
         "No rookie had ever made the Chase before, and Hamlin finished third in points. Only Jimmie Johnson and Matt Kenseth beat him."),
        ("Three Daytona 500s", _climb(D11, "2nd", "1st", "Last lap, Daytona 500, 2016"),
         "Hamlin beat Martin Truex Jr. by .011 seconds in 2016, in the closest Daytona 500 there's ever been.",
         "He won it again in 2019. J.D. Gibbs, the owner's son and the one who found Hamlin in the first place, had died a month earlier, and Hamlin said that one was for him.",
         "Then he won it in 2020, by .014 seconds this time. He was the first one to win two in a row since Sterling Marlin in 1994 and 1995."),
        ("Everything but the big one", _byyear(2006, [2, 1, 1, 4, 8, 1, 5, 1, 1, 2, 3, 2, 0, 6, 7, 2, 2, 3, 3, 6, 4]),
         "He won eight races in 2010 and had a 15-point lead on Jimmie Johnson going into the last week. He spun early at Homestead, and Johnson won the championship by 39.",
         "He started 23XI Racing with Michael Jordan, so by 2021 he was racing against cars he owned. He kept winning races for Gibbs in the meantime.",
         "In 2025, he won his 60th race at Las Vegas. He went to Phoenix and led 208 laps, and a late caution came out while he was leading. He finished sixth, and Kyle Larson got the championship. Hamlin had been trying for 20 years.")),
    "Joey Logano": _before(
        ("Sliced Bread", _big(L20, "19", "years old when he won his first race"),
         "Joey Logano is from Middletown, Connecticut. People called him Sliced Bread before he was old enough to drive on the street, as in the best thing since.",
         "He was 18 when Joe Gibbs Racing gave him Tony Stewart's old car. He won at New Hampshire that June because it started raining while he was in front. Nobody younger had ever won a Cup race.",
         "He won one more in the next three years, and Gibbs let him go. Penske put him in the #22 in 2013."),
        ("Champion three times", _byyear(2009, [1, 0, 0, 1, 1, 5, 6, 3, 1, 3, 2, 3, 1, 4, 1, 4, 1, 3]),
         "That went better. He won the Daytona 500 and five more races in 2015. He'd have had a shot at the championship that year, but he spun out Matt Kenseth at Kansas, and Kenseth got him back at Martinsville.",
         "Logano won it in 2018. He passed Martin Truex Jr. with 12 laps left at Homestead. He won it again in 2022.",
         "He got the third one in 2024 with an average finish of 17.1, which was the worst a champion had ever had. He didn't seem to mind.")),
    "Kyle Larson": _before(
        ("Off the dirt", _byyear(2014, [0, 0, 1, 4, 1, 1, 0, 10, 3, 4, 6, 3, 3]),
         "Kyle Larson is from Elk Grove, California, and he was winning on dirt tracks before he had a driver's license. Chip Ganassi put him in the #42 in 2014, and he was the Rookie of the Year.",
         "He won for the first time at Michigan in 2016. He won four races the year after that.",
         "In April of 2020, he used a racial slur during an online race. NASCAR suspended him, and Ganassi fired him. He missed almost the whole season."),
        ("Ten wins and two titles", _wins(KL5, "Las Vegas", "Charlotte", "Sonoma", "Nashville", "Watkins Glen", "Bristol", "Charlotte ROVAL", "Texas", "Kansas", "Phoenix"),
         "Hendrick Motorsports hired him for 2021 and gave him the #5. He won ten races and the championship. Nobody had won that many in a season since Jimmie Johnson in 2007.",
         "He never stopped racing on dirt. He's won the Knoxville Nationals and the Chili Bowl, and he tried the Indianapolis 500 twice.",
         "In 2025, he won his second championship at Phoenix. He finished third in the race and didn't lead a lap. Denny Hamlin led 208 of them.")),
    "Chase Elliott": _before(
        ("Champion at 18", _big(CE24, "8", "times he finished second before he won"),
         "Chase Elliott is from Dawsonville, Georgia. His father, Bill, won 44 races and a championship, and the town used to blow a siren every time.",
         "Chase won the National Series championship in 2014, when he was 18. He took over the #24 from Jeff Gordon in 2016.",
         "He finished second eight times before he won one. That was at Watkins Glen in 2018, and he ran out of gas on the way to victory lane. The siren went off back home."),
        ("Champion at 24", _byyear(2016, [0, 0, 3, 3, 5, 2, 5, 0, 1, 2, 2]),
         "Elliott had to win at Martinsville to make the final four in 2020, and he won. He had to start at the back at Phoenix the next week, and he won that too. He was the champion at 24.",
         "He broke his leg snowboarding in 2023 and missed six races. NASCAR also suspended him for one after he wrecked Denny Hamlin at Charlotte. He didn't win all year.",
         "The fans have voted him Most Popular Driver just about every season he's been around. He doesn't say much about it.")),
    "Ryan Blaney": _before(
        ("The Wood Brothers car", _big(RB21, "1st", "at Pocono, June 2017"),
         "Ryan Blaney is from Ohio, and his father, Dave, raced in the Cup Series for years. Ryan's first ride was the #21 for the Wood Brothers.",
         "He won at Pocono in 2017 with Kevin Harvick all over his bumper. Penske moved him to the #12 the next season.",
         "He won one race in 2018. Then he won one in 2019 and one in 2020. The first of those was at the Roval, when the two drivers in front of him wrecked each other in the last corner."),
        ("Blaney's year", _wins(RB12, "Charlotte", "Talladega", "Martinsville"),
         "Blaney didn't win any points races in 2022. He won the World 600 the next May, and that got it going again.",
         "He won at Talladega and Martinsville that fall and finished second at Phoenix. That was enough for the championship.",
         "He almost got another one in 2024. He finished second at Phoenix again, and his teammate, Joey Logano, finished first.")),
    "William Byron": _before(
        ("From a computer to a title", _big(WB24, "7", "wins as a rookie in the Truck Series"),
         "William Byron is from Charlotte. Most of the guys he races were in go-karts by the time they were six. Byron learned on a computer and didn't race a real car until he was a teenager.",
         "He won seven truck races as a rookie in 2016 and the National Series championship in 2017. Hendrick Motorsports gave him the #24 the year after that. He was 20.",
         "It took him 98 races to win one, at Daytona in August of 2020."),
        ("Two in a row at Daytona", _byyear(2018, [0, 0, 1, 1, 2, 6, 3, 3, 1]),
         "Byron won six races in 2023, the most of anybody, and finished third in points.",
         "He won the Daytona 500 in 2024. In 2025, he was ninth on the last lap when everybody in front of him wrecked, and he won it again.",
         "He finished third in points in 2023 and 2024 and fourth in 2025. He was still looking for a championship.")),
    "Christopher Bell": _before(
        ("From the dirt to the top of the trucks", _byyear(2020, [0, 1, 3, 2, 3, 4, 1]),
         "Christopher Bell is from Norman, Oklahoma. He won the Chili Bowl three years in a row and the Truck Series championship in 2017.",
         "Joe Gibbs Racing put him in the #20 in 2021, and he won on the Daytona road course in his second race.",
         "In 2022, he had to win at the Roval to stay in the playoffs. He won. He had to win at Martinsville three weeks later, and he won that too."),
        ("Close, mostly", _wins(("Christopher Bell", 20, 2026), "Atlanta", "CoTA", "Phoenix"),
         "He made the final four in 2023 and his brakes failed at Phoenix. He almost made it in 2024, but he'd bounced off the wall at Martinsville on the last lap, and NASCAR took the spot away.",
         "Bell won three weeks in a row at the start of 2025.",
         "He won the Southern 500 in 2026 and finished second in points. That was the best he'd ever done.")),
    "Tyler Reddick": _before(
        ("Two titles, two teams", _byyear(2020, [0, 0, 3, 2, 3, 0, 6]),
         "Tyler Reddick is from Corning, California. He won the National Series championship in 2018 and then won it again in 2019 for a different team.",
         "His first Cup win was at Road America in 2022, in the #8 for Richard Childress. He won twice more that year, and by then, everybody knew he was leaving for 23XI Racing.",
         "He won the regular season championship in 2024 by one point and made the final four. The next year, he didn't win a race."),
        ("The first three", _wins(("Tyler Reddick", 45, 2026), "Daytona", "Atlanta", "CoTA", "Darlington", "Kansas", "Phoenix"),
         "Reddick hadn't won in over a year when he won the Daytona 500 in 2026.",
         "He won the next week at Atlanta and the week after that at CoTA. Nobody had ever won the first three races of a season.",
         "He had six wins by the end of the year. He finished fifth in points.")),
    "Brad Keselowski": _before(
        ("A part-time job", _big(("Brad Keselowski", "09", 2009), "5", "races to get his first win"),
         "Brad Keselowski is from Rochester Hills, Michigan, and his family ran a race team. In 2009, he ran his fifth Cup race at Talladega in a part-time car.",
         "He was behind Carl Edwards on the last lap. Edwards tried to block him, went into the fence, and Keselowski won.",
         "Penske hired him. In 2011, he broke his ankle in a crash during a test. He won at Pocono that same week."),
        ("The phone and the trophy", _byyear(2009, [1, 0, 3, 5, 1, 6, 1, 4, 3, 3, 3, 4, 1, 0, 0, 1, 0, 0]),
         "He started 2012 by taking out his phone during the Daytona 500 and tweeting a picture of a fire on the track. He ended it by getting Roger Penske his first Cup championship.",
         "Keselowski won six races in 2014. He also got into it with Matt Kenseth at Charlotte and Jeff Gordon at Texas, about a month apart. He had to buy some new shirts.",
         "He finished second in points in 2020, and then he left Penske."),
        ("The owner", _climb(K6, "110", "1st", "Races without a win, then Darlington, 2024"),
         "Jack Roush sold him part of the team in 2022 and put a K in the name. Keselowski drove the #6.",
         "He'd gone 110 races without a win when they got to Darlington in 2024. The two cars in front of him hit each other, and he won that one.",
         "He finished 20th in points in 2025 and 19th in 2026. That September, he said he was leaving the team, as a driver and as an owner.")),
    "Chase Briscoe": _before(
        ("Mitchell, Indiana", {"kind": "wins", "rows": [(CB14, "Phoenix"), (CB14, "Darlington")] + [(("Chase Briscoe", 19, 2026), t) for t in ("Pocono", "Darlington", "Talladega", "Chicagoland", "Las Vegas", "Charlotte")]},
         "Chase Briscoe is from Mitchell, Indiana. He won nine National Series races in 2020 and got Clint Bowyer's old car, the #14. He won at Phoenix in 2022.",
         "In 2024, Stewart-Haas Racing told everybody that it was closing at the end of the season. Briscoe won the Southern 500 for them anyway, his first win in 73 races.",
         "Joe Gibbs Racing hired him to drive the #19. He won three times in 2025, including the Southern 500 again, and finished third in points. He won three more in 2026.")),
    "Alex Bowman": _before(
        ("The backup", _big(("Alex Bowman", 48, 2026), "80", "races between wins, ended in 2024"),
         "Alex Bowman is from Tucson, Arizona. He spent two years near the back with small teams. Then Dale Earnhardt Jr. got hurt in 2016, and Bowman drove his car for ten races. He won the pole at Phoenix.",
         "Hendrick Motorsports gave him the car when Earnhardt retired. He won for the first time at Chicagoland in 2019 and won four races in 2021.",
         "He missed races with a concussion in 2022 and got hurt again in 2023. He won on the street course in Chicago in 2024, and he'd gone 80 races without one.")),
    "Shane van Gisbergen": _before(
        ("Three titles in Australia, one race in Chicago", {"kind": "wins", "rows": [(SG91, "Chicago")] + [(SG88, t) for t in ("Mexico City", "Chicago", "Sonoma", "Watkins Glen", "Charlotte ROVAL")] + [(("Shane van Gisbergen", 97, 2026), t) for t in ("Watkins Glen", "Sonoma")]},
         "Shane van Gisbergen is from Auckland, New Zealand. He won three championships and 80 races in Australian Supercars, so he was already famous somewhere else.",
         "In 2023, NASCAR raced on the streets of Chicago for the first time, and Trackhouse Racing gave him a car for the weekend. He won the first Cup race he was ever in.",
         "He moved to America and went full-time in 2025. He won five races that year, and none of them were on an oval. He won two more in 2026.")),
    "Ross Chastain": _before(
        ("The Hail Melon", _climb(("Ross Chastain", 1, 2026), "10th", "5th", "Last lap at Martinsville, 2022"),
         "Ross Chastain comes from a family of watermelon farmers in Alva, Florida, so when he wins, he climbs on the roof and smashes a watermelon on the track.",
         "He won his first two in 2022, at CoTA and Talladega. That fall, he needed two more spots on the last lap at Martinsville to make the final four. He put the car in fifth gear, ran it against the wall and passed five cars in one corner.",
         "It worked, and people called it the Hail Melon. NASCAR told everybody not to do it again. He finished second in points. In 2025, he won the World 600 after starting last.")),
    "Chris Buescher": _before(
        ("A title and a win in the fog", _big(("Chris Buescher", 17, 2026), "222", "races between his first two wins"),
         "Chris Buescher is from Prosper, Texas, and he won the National Series championship in 2015. The next year, he was leading at Pocono when the fog came in. They waited a while, and it didn't go anywhere, so he won.",
         "He didn't win again for 222 races, until Bristol in 2022.",
         "He won three times in 2023 and finished seventh in points. In 2024, he lost at Kansas by .001 seconds, which is the closest finish there's ever been.")),
}
