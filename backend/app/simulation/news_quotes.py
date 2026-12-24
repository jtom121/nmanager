"""Quotes for NASCAR News.

Every quote here has several versions, so a story that comes back later in
the season (or in a later season) doesn't read the same way twice.

QUOTE_VERSIONS   other ways to say a quote that's written into a story in
                 engine.py. Each entry is (how the original quote starts,
                 [versions]). A quote split around "he said" is a tuple with
                 one string per part.
ADDED_QUOTES     quotes for stories that were written without one, by the
                 name of the function that builds the story.
EVENT_QUOTES     quotes for the "something unusual happened" stories.

Write versions without quotation marks or a closing comma/period, and
without pronouns for a specific driver.
"""
import random
import re

QUOTE_VERSIONS = [
    # --- Garage talk ---
    ("It isn't the first time, and if someone", [
        ("There's racing hard and then there's whatever that was", "I'll remember it. That's all I'm going to say about it"),
        ("I've seen the replay about ten times and it looks worse every time", "We'll have a conversation. How that goes is up to the other side"),
        ("I got used up, plain and simple", "I don't start these things, but I'm not going to sit back and take it either"),
    ]),
    ("I'm not surprised. You see how", [
        ("I've got nothing nice to say, so I'm trying not to say anything", "it's a long season, and we've all got good memories"),
        ("That was a choice. Everybody in the garage knows it", "I'd rather settle it on the track than in front of a microphone"),
        ("Go ask the guys in my shop who have to fix it how they feel", "I expected better, honestly"),
    ]),
    ("Whether that's NASCAR, me or the next", []),
    ("I've been racing a long time. When you're my age", []),
    ("keep [", []),
    # --- Winning ---
    ("As soon as we hit the track, none", [
        ("I honestly try not to count them", "The minute you think you've got this sport figured out, it'll humble you"),
        ("Streaks are for you guys to write about", "We show up Friday with a blank sheet of paper just like everybody else"),
        ("It feels great, I'm not going to lie", "But nobody's handing us a head start this week because of it"),
    ]),
    ("Business as usual", [
        ("Same routine, same notebook, same bad coffee", "The last thing we want to do is change something that's working"),
        ("We don't talk about it in the shop", "Everybody knows, nobody says it"),
    ]),
    ("When you're hot, you're hot", [
        ("Everything I ask for in the car, I'm getting", "I'm going to ride this as long as it'll let me"),
        ("I've been on the other side of this", "So I'm enjoying every bit of it"),
        ("I don't know what we're doing right, but nobody touch anything", "That's an order"),
    ]),
    ("A win like that doesn't fix everything", [
        ("I slept about two hours and I'd do it again tonight", "but Monday morning we were already talking about the next one"),
        ("You forget how good it feels, and then it happens again", "now everybody in the shop's walking a little faster"),
        ("The trophy's already on the shelf", "nobody's going to care what we did last week once the green flag drops"),
    ]),
    ("We've been firing on all cylinders lately", [
        ("I feel like I could run a hundred laps in a row without missing a mark right now", "it's a fun place to be, and we want to stay in it"),
        ("The car's been good, the stops have been good and I haven't messed it up", "that last part's the hard one"),
        ("We're not doing anything fancy", "we're just not beating ourselves, and that goes a long way out here"),
    ]),
    ("The car's just fast right now", [
        "When it's this good, my job is mostly to stay out of the way",
        "We've had years where we couldn't lead a lap, so no, I'm not going to apologize for it",
        "They'll catch up. They always do. We'd like to win a few more before that happens",
        "It's one of those stretches you'll tell your kids about",
    ]),
    ("We knew we didn't have the fastest car", [
        "I'll be honest, when he made the call I thought we'd just thrown it away",
        "That one belongs to the guys on the pit box. I just drove it home",
        "Fastest car doesn't always get the trophy. Today it was the smartest one",
    ]),
    ("After all, it's just an empty cup", [
        "I've already cleared a shelf.",
        "I hear it's heavy. I'd like to find out for myself.",
        "It'd look nice on the kitchen table, don't you think?",
        "I'm not picky. I'd take it with a dent in it.",
    ]),
    ("Every year your results decline", [
        "Charters are worth what somebody will pay, and right now somebody will pay a lot,",
        "It's a tough business when the results aren't there,",
    ]),
    # {S} is He or She, {s} he/she, {o} him/her and {p} his/her.
    ("{S}'s pretty impressive, there's some", [
        ("I followed {o} for about ten laps in practice, and I learned something", "I'm not going to tell {o} that, though"),
        ("The speed's real. You can't teach that part", "the rest of it comes from getting your teeth kicked in for a year or two"),
    ]),
    ("{S}'s exactly the kind of young talent", [
        ("Every team in the garage has {p} name on a whiteboard somewhere", "we've got a whiteboard, too"),
        ("You don't get many like that", "the hard part is that everybody else can see it, too"),
    ]),
    ("{S}'s fast, no question", [
        ("I like what I see", "Sundays are a different animal, though. {S} will find that out"),
        ("The talent's there", "what I want to see is how {s} handles a bad day"),
    ]),
    ("{S}'s still got some development left", [
        ("{S} asks more questions than anybody in the building", "that's the kind of driver you want to bet on"),
        ("We're not going to rush it", "but yeah, we know what we've got"),
    ]),
    ("{S}'s better than {p} results", [
        "Put {o} in a top car and you'd be talking about a title contender",
        "Watch what {s} does with that thing on a long run. It shouldn't be possible",
    ]),
    ("{S}'s a natural, honestly", [
        "That's the most fun we've had with a guest in months",
        "I think {s} got more laughs than I did, and I'm not happy about it",
    ]),
    ("{S} has my vote for most popular", [
        "{S} stayed until every kid had an autograph",
        "You can tell when somebody's just here for the picture. That wasn't the case today",
    ]),
    ("The fanbase {s}'s built is different", [
        ("We can't keep the hats in stock", "I've had to reorder twice since the spring"),
        ("People feel like they know {o}", "you can't buy that with a marketing budget"),
    ]),
    ("It's pretty surreal honestly", [
        "I get more nervous on the pit box than I ever did in the car. I have to walk away sometimes. But I wouldn't trade it for anything.",
        "People keep asking me for advice to pass along. I just say hit your marks and call your mother.",
        "I spent years telling people it's a hard way to make a living, and nobody in my house listened. I'm glad about that now.",
    ]),
    ("A lot of that's up to {o} now", [
        "We'll see. It takes a lot of luck and a lot of work. The work part's covered.",
        "I'd love it. I'd race {o} hard, too.",
        "One step at a time. I've had to learn to say that, too.",
    ]),
    # --- Racing at a certain track ---
    ("Pack racing is tough", [
        ("You can do everything right for 180 laps and still leave on a hook", "It's a chess match at 190 miles an hour"),
        ("I'll have a headache by the end of Stage 1", "You're looking out the windshield, the mirror and both windows all at once"),
        ("The best place to be is in front, and the second-best place is home on the couch", "Anywhere else, you're just hoping"),
    ]),
    ("I hate it, I think it needs to go", [
        "I'd skip it if they'd let me. It's a coin flip with a repair bill.",
        "Ask me after the race. If I'm still running I'll tell you I love it. If I'm not, you'd better bleep it.",
        "I don't like putting my day in somebody else's hands, and that's all this race is.",
    ]),
    ("It's a good chance for us to win", [
        ("I circle this one every year", "if we're still rolling with ten to go, we've got as good a shot as anybody"),
        ("Nobody's a favorite here and nobody's an underdog", "find a friend and hang on"),
    ]),
    ("Our fans love these races because", [
        ("You can't take your eyes off it, and that's what makes it special", "Thirty-plus cars all have a real shot at the end"),
        ("Every time we come here, somebody new becomes a star", "There's nothing else like it in sports"),
    ]),
    ("It's a mental struggle, always have", [
        "You can't take a single lap off. The second you relax is the second you're in it",
        "I'm more tired after this race than any other one, and I've barely turned the wheel",
        "You're making a decision every half-second. Most of them had better be right",
    ]),
    ("This is definitely one we look forward to", [
        ("I've felt good here since the first time I made a lap", "that doesn't mean a thing if we unload slow, though"),
        ("If I could pick one track to run every week, it'd be on the short list", "we've got a good notebook, so the rest is up to me"),
        ("Everybody keeps telling me I'm the favorite", "I'd rather they told me that after the race"),
    ]),
    ("I don't think anyone leaves a short track happy", [
        ("My right front's going to be on fire and so is my temper", "it wouldn't be a short track otherwise"),
        ("Bring extra fenders", "everybody has a plan until they get moved out of the groove"),
        ("Five hundred corners and somebody's in your way in every one of them", "I love it, though. Don't tell anyone"),
    ]),
    ("It's definitely a place where emotions can", [
        ("I've lost my cool here before", "you tell yourself you won't, and then somebody drives in a car length too deep"),
        ("You've got to pick your battles", "there are about four hundred of them, so pick carefully"),
    ]),
    ("Sometimes the only way to get past another", [
        ("The bumper's there for a reason", "I'm not saying I'm going to use it. I'm not saying I'm not"),
        ("I'll ask nicely the first time", "after that it's a short track, and they know the deal"),
    ]),
    ("It's not the most exciting track to talk", [
        "You find out who did their homework here. There's no pack to hide in",
        "It's all about the long run. Anybody can be fast for five laps",
        "If you can balance a car here, you can balance it anywhere",
    ]),
    ("Anybody can win these races if they stay", [
        ("You need to be good, and then you need to be lucky, and not in that order", "that's why we love it and hate it"),
        ("There'll be guys up front that nobody's talking about right now", "I'd like to be one of them"),
    ]),
    ("In traffic like that, you're basically flying", [
        "Your spotter's worth half a second a lap here. Maybe more",
        "The guy on the roof is driving the car as much as the guy in the seat",
    ]),
    ("You can have the fastest car and still lose if", [
        "We'll see glowing rotors by the end of the first run. Whoever saves something wins it",
        "The brake pedal is a bank account here. Spend it early and you'll be broke by the end",
    ]),
    ("Everybody's a little more on edge at night", [
        "The track cools off and the drivers heat up",
        "Something about the lights makes people brave. Sometimes too brave",
    ]),
    ("Clean air is worth more than anything else", [
        "If you're the leader, it's a Cadillac. If you're third, it's a dump truck",
        "We'll trade tires for track position all day long here",
    ]),
    ("This is our bread and butter", [
        "We've spent more time on this package than anything else in the shop",
        "These are the tracks that make or break your season",
    ]),
    ("If it ends up looking like that", [
        ("I'd be doing a rain dance if I were in that car", "some people are just calm when everybody else is sliding around"),
        ("Most of us are hanging on out there in the wet", "that car just looks like it's out for a Sunday drive"),
    ]),
    ("It's a challenge for sure. You have to be on your A-game", [
        "I grew up racing in the mud and the rain. It doesn't bother me much.",
        "Everybody's equal when nobody can see. I like that.",
        "You're looking for grip in places you'd never put the car on a dry day. It's fun, in a scary sort of way.",
    ]),
    ("Last time we were here, we worked really", [
        ("I've already made the call, let's put it that way", "I'm not getting left hanging without a partner this time"),
        ("Everybody's making deals this week", "half of them won't last ten laps"),
    ]),
    ("It comes and goes depending on the packages", [
        ("If it's fast, somebody'll figure it out by the second practice", "and then we'll all be doing it"),
        ("I've got mixed feelings about it", "it works great right up until it doesn't"),
    ]),
    ("We take driver input seriously", [
        "The drivers told us what they were feeling, and we listened",
        "Safety is never a finished job. This is the next step",
    ]),
    ("You can't just bolt on a road course package", [
        ("It's braking, it's shifting, it's turning right. Everything we don't do the rest of the month", "it's a completely different car"),
        ("Half the shop's been sleeping on the simulator couch", "you win or lose this one before you get here"),
    ]),
    ("We test this stuff in the offseason", [
        ("I used to dread these races. Now I look forward to them", "you put the laps in and it pays you back"),
        ("I've worn out a simulator getting ready for this one", "we'll see if it was worth it"),
    ]),
    ("It's not a massive change, but it's enough", [
        ("I walked it this morning and it's different than it looks on TV", "somebody's going to miss a corner, and I'd rather it wasn't me"),
        ("You brake where you always braked and suddenly you're in the wrong zip code", "give us a day and we'll figure it out"),
    ]),
    ("The long run is where this one gets decided", [
        "You'll see guys look like heroes for ten laps and disappear by lap 40",
        "Save your tires, save your tires, save your tires. That's the whole meeting",
    ]),
    ("Some guys just have a knack for this place", [
        ("You look at the data and it doesn't make any sense, and then you look at the stopwatch", "I'd bottle it if I could"),
        ("Every time we come here we chase that one car", "I'm getting tired of looking at the back bumper"),
    ]),
    ("There's nowhere to hide in the setup here", [
        "If you're off by a hair, you're off by half a second",
        "I can fix a lot with my hands, but not here",
    ]),
    ("It's a balance. Too aggressive on setup", [
        "Whatever you pick, there'll be a point in the race where you wish you'd picked the other one",
        "Everybody's fast on Friday. We're trying to be fast on Sunday afternoon",
    ]),
    ("Last year's data says track position", [
        ("We've got three plans and I like two of them", "ask me again after practice"),
        ("There's going to be a moment where you have to guess", "we'd just like to guess with better information"),
    ]),
    ("We've been chasing a little bit of an edge", [
        "I'm not going to tell you what it is. I will tell you we're smiling",
        "It's a small thing. All the big things have already been found",
    ]),
    ("Those last few laps on fumes are", [
        "I do the math four times and I still don't believe it",
        "If you see me holding my breath with five to go, now you know why",
    ]),
    ("Looks like we could have a window to get to", [
        ("There's a line of showers that can't make up its mind", "I'd bring a poncho and a good book"),
        ("If they start on time, they've got a chance", "that's a big if at the moment"),
    ]),
    ("Once we wave the green flag, get the vortex", [
        "I've been told the rain always goes around this place. I've also been soaked here three times.",
        "I don't believe the forecast until I'm standing in it.",
    ]),
    # --- Frustration and rebounds ---
    ("It's frustrating", [
        ("I'm out of ways to say it", "The speed shows up, then it goes away, and we don't have a good answer for why"),
        ("I'm not going to sugarcoat it", "We're not where we need to be, and I'm part of the reason"),
        ("I look at the stat sheet too, believe me", "Nobody's more tired of it than I am. We've got to get better, all of us"),
    ]),
    ("I sucked today", [
        ("That one's on me", "Good car, good stops, bad driver"),
        ("I drove it like a rookie", "These guys deserve better than what I gave them"),
        ("I don't have an excuse for you", "I overdrove it all day, and I kept doing it"),
    ]),
    ("Not where we want to be, obviously", [
        ("We just missed it, from the time we unloaded", "you try to fix it on every stop, and all you do is find new problems"),
        ("I'd love to blame somebody, but there isn't anybody", "it was just one of those days where nothing we touched got better"),
    ]),
    ("Be like a goldfish", [
        "You've got until Monday lunch to be mad about it. After that, it's gone.",
        "I've already forgotten it. What race were we talking about?",
        "The windshield's bigger than the mirror for a reason.",
    ]),
    ("We sucked at the", [
        ("I'd rather not talk about last week, if that's OK", "this is a better track for us and a better car. I'd put money on it"),
        ("Last week was a dumpster fire", "the good news is there's another race, and there's always another race"),
        ("I watched it back once and that was plenty", "we learned what not to do. That counts for something"),
    ]),
    ("Never say never. But we might", [
        "I'd settle for a clean day and a car with all four fenders on it.",
        "Let's run up front for a while first and see how that feels.",
    ]),
    ("We know we can win, we've done it. We just have", [
        "We didn't forget how. It just feels that way some Sundays.",
        "The same people who won are still in this building. That's what I remind myself.",
    ]),
    ("I think if we didn't have bad luck", [
        ("I've been thinking about walking under some ladders to even it out", "we've had the car to do it a few times and something always comes up", "It'll turn around. I just wish it'd hurry up"),
        ("I'm about ready to sage the race car", "we've been close enough to smell it", "One. I just want one, and then we can talk about the rest"),
    ]),
    ("It's a long season and it's far from over", [
        ("I'm not panicking, and nobody in my shop is either", "you put yourself in position enough times and one of them goes your way", "We've had the car. We just haven't had the day"),
        ("I've been through dry spells before", "you keep your head down and you keep working", "I promise nobody wants it more than we do"),
    ]),
    ("We've won this year, we know we can do it", [
        ("It's not like we forgot where Victory Lane is", "we've just been a step off lately", "One good weekend and nobody's asking me this question"),
        ("I'd be more worried if we hadn't already proved it", "it's the little things right now", "A stop here, a restart there. Clean that up and we're back"),
    ]),
    ("We've worked together well in the past", [
        ("I've got nothing bad to say about anybody over there", "Sometimes a car needs a new set of ears, and so does the guy driving it"),
        ("It wasn't one thing. It was a hundred little things", "I wish them luck, and I mean that"),
    ]),
    ("We've got bigger problems than our crew", [
        ("Nobody asked me", "if you want my opinion, we're losing one of the good ones"),
        ("I found out about the same time you did", "I'll work with whoever's up there, but I didn't ask for this"),
    ]),
    ("It's a chance to regroup, get back to what", [
        ("Those guys bust their tails, so it's not a punishment", "we're giving away spots every time I come down pit road, and that has to stop"),
        ("I love my guys. It's not personal", "the clock doesn't care who your friends are"),
        ("Sometimes a fresh look is all you need", "we'll know pretty quick if it was the right move"),
    ]),
    ("That's on me. You're right on the edge", [
        ("I looked down and I knew it before they told me", "you push for a tenth and it costs you thirty seconds"),
        ("I'll buy the crew lunch for that one", "they were perfect and I gave it all back"),
        ("There's no arguing with the computer", "I was too fast, and we paid for it"),
    ]),
    ("Those guys are as good as anybody", [
        ("Nobody feels worse about it than they do", "they've saved my day plenty of times, so I'm not going to throw stones"),
        ("It happens to every team out here", "we'd just like it to happen to somebody else for a while"),
    ]),
    ("We're due for some luck", [
        "I've stopped asking what else can go wrong, because it keeps answering",
        "If there's a black cat around the garage, somebody please find it a home",
        "You can't fix luck with a wrench. Believe me, we've tried",
        "At some point you just have to laugh about it. I'm almost there",
    ]),
    ("We felt like we got a raw deal", [
        ("Show me where it is in the rule book", "I've read it cover to cover since Sunday and I'm still looking"),
        ("I've seen that go uncalled ten times this year", "all we're asking is for somebody to walk us through it"),
    ]),
    ("Race control has a hard job", [
        ("I'm trying to be a good boy here", "I don't agree with it, but it's over"),
        ("I'll let the team handle that one", "I'd rather keep my money in my wallet"),
    ]),
    ("We saw a window and we took it", [
        ("Everybody zigged, so we zagged", "if it goes the other way, you're asking me a much meaner question"),
        ("I had about four seconds to decide", "my heart rate still hasn't come down"),
    ]),
    ("I've got some thoughts, but I'll keep most", [
        ("I'm going to go home, hug my dog and not look at my phone", "that's probably best for everyone"),
        ("You saw it. I saw it. Everybody saw it", "I don't know what else there is to say"),
        ("I had a car that could win and I didn't win", "draw your own conclusions"),
        ("I'd do a few things differently, and I think a few other people would, too", "that's racing, I guess"),
    ]),
    # --- Runs that stood out ---
    ("Good track for us, that helps", [
        ("I kept waiting for the other shoe to drop, and it never did", "we've been better than our finishes, and today it finally showed"),
        ("I had to check the scoring pylon twice", "I hope people got a good look at our sponsor"),
        ("We never put a wheel wrong", "it's amazing how fun this job is when that happens"),
    ]),
    ("We've got a car capable of winning", [
        ("I could read the winner's bumper sticker", "I'll be thinking about that last run all week"),
        ("First loser, right? No, I'm proud of these guys", "keep putting us up there and we'll get one"),
    ]),
    ("Second stings, but we'll take", [
        ("Ask me tomorrow and I'll tell you it was a good day", "right now I just want to run it again"),
        ("I gave it everything I had, and so did they", "that's about all you can do"),
    ]),
    ("We're not trying to make noise", [
        ("Nobody's asked me for an interview in a month. That's fine with me", "we're just stacking them up"),
        ("Tenth is boring until you do it six weeks in a row", "then people start looking at the standings"),
    ]),
    ("You can't think about it as one race", [
        ("I'd be lying if I said I didn't know exactly how many points it is", "you can't race scared, but you can't be dumb, either"),
        ("Every pass is a point, and every point matters", "I'm fighting for 14th like it's for the win"),
    ]),
    ("We're chasing something, honestly", [
        "Some weeks we hit it and some weeks we're lost. I'd rather be bad all the time. At least you'd know where to look",
        "The simulator says we should be fast. The racetrack disagrees",
    ]),
    ("This is one of those weekends where a name", [
        ("Don't look at the points this week. Look at who can turn right", "there are three or four cars in the back half that'll scare people"),
        ("I'd keep an eye on that car", "road racing doesn't care where you were last Sunday"),
    ]),
    ("It's a specialty now, you can't just run", [
        "Ten years ago you could fake it. You can't fake it anymore",
        "We build this car from the ground up for three or four weekends a year",
    ]),
    ("We found something in the data we like", [
        "It's either going to be really good or really embarrassing",
        "We've been sitting on it for a few weeks. This felt like the right place to try it",
    ]),
    ("We built a program that travels well", [
        "We don't have a bad track right now, and that hasn't always been the case",
        "It's people. We've kept good people, and it shows up on Sunday",
    ]),
    ("We know what's at stake here", [
        "Nobody's going home early this month, let's put it that way",
        "We've got meetings about our meetings. We'll find it",
    ]),
    ("Hopefully that won't be necessary", [
        ("I appreciate the backup plan. I don't plan on using it", "I've had enough of watching on TV"),
        ("They keep telling me to be patient", "I keep telling them I'm a race car driver"),
    ]),
    ("A lot of it's just running the sim", [
        ("I've watched every lap of every race I missed", "it's the worst seat in the house"),
        ("Rehab, sim, sleep, repeat", "I've never been this rested in my life and I hate it"),
    ]),
    ("We had a fast car, we knew that", [
        ("I passed some of those guys twice", "I kind of enjoyed it, to be honest"),
        ("You start back there and you've got nothing to lose", "we just picked them off one at a time"),
        ("The view from the back isn't great, so I didn't want to stay long", "these guys gave me something to work with"),
    ]),
    ("The car had speed, we just didn't", [
        "It's a nice little bonus. I'd trade it for ten spots at the end",
        "For one lap, we were the best car on the track. We need about 300 more of those",
        "Clean air and fresh tires, and it was a rocket ship. Then we had to go race people",
    ]),
    ("I saw a hole and I went for it", [
        "I figured I'd rather wreck trying than ride around in second",
        "I waited and waited, and then there wasn't any more waiting to do",
        "My spotter was yelling something, but I'd already turned the wheel",
    ]),
    # --- Careers ---
    ("I try not to think about it too much", [
        ("I'm not dead yet, you know", "but sure, you start counting. I'd be lying if I said I didn't"),
        ("I don't have forever, and I know that", "it makes you enjoy the good days more. It makes the bad ones worse, too"),
        ("My family keeps asking me when I'm going to win it", "I'd like to have an answer for them"),
    ]),
    ("I've seen a lot of", []),
    ("I think we make each other better drivers", [
        "We text each other after every race. It's not always friendly.",
        "I check the results and that's the first name I look for. I'm guessing it's the same the other way.",
    ]),
    ("It's still early enough that anything", [
        ("I'm still learning where to park at half these places", "I've got the best teachers in the garage"),
        ("Ask me in November", "nobody here treats me like a rookie, and that's helped a lot"),
    ]),
    ("That's a big one for this team", [
        "I called my mom before I even got out of the fire suit",
        "I spent half the race passing people I had posters of",
        "It's one day, but it's a day I'm going to remember for a long time",
        "Nobody can tell me I don't belong now",
    ]),
    ("Year two you know the tracks", [
        "Last year I was drinking from a fire hose. This year I can actually taste it, ",
        "I'm not surprised by things anymore. That's worth a couple of tenths by itself, ",
        "I made every mistake there is to make last year, so I figured I'd try something else, ",
    ]),
    ("Everybody talks about the sophomore slump", [
        "Last year nobody expected anything. It's different when they do, ",
        "I don't believe in slumps. I believe in working harder, so that's what we're doing, ",
        "Turns out the rest of the field got better, too, ",
    ]),
    ("I'm having more fun than ever", [
        "I had younger drivers asking me when I'd hang it up. They've stopped asking",
        "I quit worrying about what I had left and just started driving again",
        "The knees hurt more, but the car doesn't know that",
    ]),
    ("Showing up every week is the job", [
        "I've raced sick, I've raced sore and I've raced tired. I've never regretted it",
        "My dad never missed a day of work. I guess it rubbed off",
        "I didn't know until somebody told me. I just keep getting back in the car",
    ]),
    ("You don't think about the numbers when", [
        "It goes by so fast. I remember the first one like it was last week",
        "It mostly means I'm getting old. But I'm grateful somebody keeps giving me a car",
        "I'd have been happy with one. I mean that",
    ]),
    ("Records are cool", [
        "I know who's on that list, and it's a little hard to believe my name's near theirs",
        "Somebody'll tell me about it when I'm done. Right now I've got a race to win",
        "I'd love to have it. I'm not going to pretend I don't know the number",
    ]),
    ("It'll come. When it does", [
        "I think about it every single day. Somebody's got to win every week, so why not me",
        "I've finished everywhere but first. I know the rest of the way there",
        "People ask if I'm frustrated. I'm still racing in the Cup Series. I'm all right",
        "I've had the celebration planned for years. It's getting pretty elaborate",
    ]),
    ("We're right there. We just need", [
        "You can feel it in the shop. Nobody's saying it, but everybody's thinking it",
        "I'm done with moral victories. I want the real kind",
        "We've knocked on the door long enough. I'm about ready to kick it in",
    ]),
    ("I can't worry about that. All I can do", [
        "Winning takes care of all of it. We'd better start winning",
        "I've been in this spot before. You drive hard and let the paperwork sort itself out",
        "I'd like to stay. That's not really up to me, is it",
        "I read the rumors, too. Some of them are news to me",
    ]),
    ("Never say never", [
        "My family's going to see this, so no comment",
        "I still have a helmet, and it still fits",
        "I got a phone call. I'll leave it there",
    ]),
    ("Nobody hands you a second one", [
        "Everybody's bringing their best shot at us, and I love it, ",
        "The first one, you're just hanging on. This time I'm enjoying it, ",
        "I like seeing that trophy when I walk in. I'd like it to stay where it is, ",
    ]),
    ("It hasn't been the year we wanted", [
        "You don't get to keep it because you had it. We've been reminded of that, ",
        "Everybody caught up and we stood still. That's the honest answer, ",
        "I don't feel like a champion right now, I'll tell you that, ",
    ]),
    ("I just wanted to show I can still", [
        "I'd forgotten how much my neck hurts on Monday. It was worth it",
        "They told me one race. I might have to renegotiate",
    ]),
    ("You never stop wanting to race this", [
        "I told everybody I was done. I lied",
        "I've still got one more good one in me. I hope it's this one",
    ]),
    ("This place has been good to me", [
        "I've been trying to look around more. You spend twenty years not looking around",
        "I told myself I wouldn't get emotional. I got as far as the tunnel",
        "The fans here have been incredible. I'd love to give them something to yell about",
    ]),
    ("These cars are a handful on a road course", [
        "I had a blast. I'd come back tomorrow if they'd have me",
        "They race a little differently over here. I've got the tire marks to prove it",
    ]),
    ("I've had time to think about it", [
        "I've said I'm sorry to the people I needed to say it to. Now I'd like to drive",
        "Watching from home is the worst thing they could've done to me. It worked",
    ]),
    ("Everything's great", [
        ("I'm just here so I don't get fined", "I think we've got a good car, and I'd like to go drive it"),
        ("I served my time, and that's all I've got to say", "let's talk about racing"),
        ("I had a nice, quiet weekend at home", "I'd prefer not to have another one"),
    ]),
    ("There was nothing intentional about it", [
        ("They've got their opinion and I've got mine. Theirs counts", "I'll be fishing, if anybody needs me"),
        ("I made a mistake. I didn't make the one they think I made", "I'll be back, and I'll still race hard"),
    ]),
    ("That was ridiculous", [
        ("I've got no problem with hard racing. That wasn't it", "I'm just glad I'm standing here talking to you"),
        ("You can take the race away from me. Don't put me in the hospital", "I'll move on, but I won't forget"),
    ]),
    ("We're making good progress", [
        ("I'm bored out of my mind, which the doctors say is a good sign", "they won't give me a date, so I've stopped asking. Mostly"),
        ("Every day's a little better than the last one", "I've never wanted to sit in a hot race car this badly"),
    ]),
    ("It's good to be back", [
        ("I tried being a fan. I'm terrible at it", "I'm sure I'll be sore on Monday, and I can't wait"),
        ("I missed the noise, I missed the smell, I even missed you guys", "now let's see if I remember which pedal's which"),
    ]),
    ("I'll be back as soon as the doctors", [
        "I'm sore, I'm mad and I'm going to be fine. In that order",
        "It could have been a lot worse. I'll heal up and I'll be back",
        "Somebody keep my seat warm. Not too warm",
    ]),
    ("I'm just trying to win races where I am", [
        "I'd be lying if I said I hadn't thought about it. A lot",
        "My phone's been ringing. I let my agent answer it",
        "I'd go tomorrow. But I've got a race to win here first",
    ]),
    ("There are a lot of people back home in", [
        "The time difference is brutal, and they still stay up for every lap",
        "I hope there's a kid back home watching who thinks this looks like fun",
        "I had to explain to my grandparents why we only turn left. Now they're experts",
    ]),
    ("This is for everyone back home", [
        "I can't imagine what's going on back home right now. I need to find my phone",
        "People told me it was too far to come for this. It wasn't",
    ]),
    ("Some places just fit your style", [
        "I couldn't tell you why. I just feel at home here",
        "My family says I'm in a better mood this week. They're right",
        "I'd like them to move half the schedule here",
    ]),
    ("All my family and friends will be there", [
        "I'm about sixty tickets in the hole, and it's only Wednesday",
        "I used to sit in those stands. I still can't believe I get to be on the other side of the fence",
        "Everybody I went to school with thinks they can get a garage pass. Everybody",
    ]),
    ("Thanksgiving's going to be fun", [
        "Mom's not picking a side. We both asked",
        "That's been going on since we were about five years old",
        "I'm going to bring it up at every family dinner for the rest of my life",
    ]),
    ("Any laps are good laps", [
        "I can't sit still on a Saturday. My family will tell you",
        "It's a free test session with a trophy at the end",
        "These kids don't care who you are. It keeps you sharp",
    ]),
    ("Those are the races everybody grows", [
        ("I used to pretend to win these in the driveway", "I'm going to need a bigger shelf"),
        ("You start with one and it feels impossible that there'd be another", "I don't have the words. I'll have them tomorrow, maybe"),
    ]),
    ("I'd be lying if I said I didn't think", [
        ("Everybody's asked me about it since we got here", "I'd love to stop being asked, and I know exactly how to do that"),
        ("I know what's missing. I've got a spot picked out for it", "wanting it more doesn't make the car any faster, though"),
    ]),
    ("I sign the checks, then I go drive", [
        "I fired the driver twice last month. He keeps showing up",
        "When I tear up a car, I know exactly what it costs. It makes you think",
        "I've got a payroll meeting at 9 and practice at 11. It's a normal Friday",
    ]),
    ("We all share information", [
        "I look at the same data. I just can't make mine do what theirs does",
        "I'm happy for the other car. I'd be happier if I was in front of it",
        "It's our turn to be the slow one, I guess. It goes around",
    ]),
    ("We'll talk about it. That's not how", [
        "We've got a meeting on Tuesday, and I'd imagine it'll be a long one",
        "I'd expect that from thirty-some other guys. Not that one",
        "Same shop, same parking lot. We'll sort it out",
    ]),
    ("At some point you run out of patience", [
        ("I've been nice about it. I'm done being nice", "Next time, I won't lift"),
        ("Once is racing. After that, it's something else", "I've got a bumper, too"),
    ]),
    ("It's hard racing. Nobody's doing anything", [
        "We keep ending up in the same place at the same time. I don't have an answer for that.",
        "I don't have a problem with anybody. I think somebody's got a problem with me.",
    ]),
    ("I saw that wreck in my mirror", [
        ("You never want to see that, no matter who it is", "I sent a text right after the race, and I was glad to get one back"),
    ]),
    ("Obviously, you know, thankful", [
        ("I'm just happy to be putting on the fire suit again", "nobody in this shop ever made me feel like I was in the way"),
        ("I've been counting the days", "I owe a lot of people a thank-you, and I'd like it to be a good finish"),
    ]),
    ("At first I didn't realize anything", [
        ("I climbed out and thought I'd gotten away with one", "about ten minutes later, I knew I hadn't"),
    ]),
    # --- Teams, sponsors, fans ---
    ("They told me we had a special paint scheme", [
        ("I had the diecast of that car when I was a kid", "I almost don't want to race it. Almost"),
        ("They pulled the cover off and I got goosebumps", "I just hope I bring it back in one piece"),
    ]),
    ("Those conversations are ongoing", [
        ("We don't talk about contracts in public", "they've been terrific partners and we'd love to keep it going"),
        ("Nothing's signed, but everybody's smiling", "that's usually a good sign"),
    ]),
    ("We're excited to have them on board", [
        "They wanted to be with somebody who's going places, and so did we",
        "They came to one race and they were hooked",
    ]),
    ("You can't lose sight of the bigger picture", [
        "I had about an hour blocked off and I stayed for four. I'd do it every week if they'd let me",
        "I got a lot of help on the way up. This is the least I can do",
    ]),
    ("That's the stuff that grows the sport", [
        ("My kids don't watch every lap, but they watch that car", "you can't teach that"),
        ("Win or lose, something's going to happen around that car", "that's what people buy a ticket for"),
    ]),
    ("When we talk charter sales", [
        ("Everybody wants one until they see the price", "I'll believe it when somebody signs something"),
    ]),
    ("We don't play favorites here", [
        ("I tell them both the same thing: race hard, and don't tear up my cars", "so far, so good"),
        ("Honestly, it's a good problem to have", "I'd rather have two cars up there than one"),
    ]),
    ("We'll take our medicine", [
        ("There's no excuse for it, and we won't make one", "we'll go through every step and fix it"),
    ]),
    ("It's disappointing, obviously", [
        ("I drove my tail off for that, and now it's like it never happened", "I trust my guys. We'll get to the bottom of it"),
        ("You feel sick to your stomach", "nobody was trying to get away with anything, but the rule's the rule"),
    ]),
    ("It's one of the weekends that means more", [
        ("I've got names written on the roof of my car this week", "that's who I'm racing for"),
        ("I met some of the survivors on Friday", "puts a bad pit stop in perspective, I'll tell you that"),
    ]),
    ("It's the longest race of the year and it's", [
        ("I got to meet the family whose name is on my windshield", "you don't complain about being hot in the car after that"),
        ("We get to do this because of them", "that's what I think about during the anthem"),
    ]),
    ("Any weekend we get to honor the people", [
        ("We took a lap with some of the troops this week", "they were asking for my autograph, and I said they had that backward"),
    ]),
    ("It's a short race, so you have to go", [
        ("There aren't any points, so there aren't any manners", "bring the trophy or bring back the steering wheel"),
        ("It's a million bucks. Nobody's going to lift", "I certainly don't plan to"),
    ]),
    ("We know there's a learning curve", [
        "Everybody in this garage started somewhere. This is our somewhere",
        "We're going to take our lumps, and then we're going to give some out",
    ]),
    ("I've been retired long enough", [
        "I told them I'd do it if there was a recliner in the hauler",
        "The mind remembers everything. The back remembers more",
    ]),
    ("Some things never change", [
        "We've been doing this for thirty years, and neither of us will give an inch",
        "I said it was a dirty move thirty years ago, and I said it again today",
    ]),
    # --- End of the season ---
    ("This is just surreal", [
        ("I don't know what to say. I've practiced this since I was six and I don't know what to say", "everybody who ever changed a tire for me won this. I can't wait to see my family"),
        ("Somebody pinch me", "I thought about every person who ever helped me get here on that last lap. I could hardly see the wall"),
    ]),
    ("I'm so proud of these guys", [
        ("It never gets old. I promise you, it never gets old", "we got knocked down this year, and nobody quit"),
        ("I didn't think anything could feel like the first one", "I was wrong. This group's special"),
    ]),
    ("These guys put on a championship-level", [
        ("I'm going to replay this one for a long time", "they were a little better than us when it counted. That's a tough one to swallow"),
        ("I'd love to tell you I'm proud of the season, and I will be. Just not tonight", "somebody else is holding our trophy, and it hurts"),
    ]),
    ("Only one guy can win it all", [
        ("I'd trade a few of those trophies for the big one", "you can't have the bad days we had and expect to win a title"),
        ("We won plenty. We just didn't win enough of the other days", "it's a funny sport that way"),
    ]),
    ("We're thrilled with how many new fans", [
        ("You can feel it when you walk through the gates", "there are kids wearing driver shirts everywhere you look"),
    ]),
    ("Our fans love tuning in every week and", [
        ("I gave up trying to predict it around the third race", "that's exactly the way we like it"),
    ]),
]

# (who is talking, [quotes]). "driver" is the driver the headline is about.
_TEAM = "a team representative"
_CHIEF = "one crew chief"
ADDED_QUOTES = {
    "build_manufacturer_switch_rumor_news": (_TEAM, [
        "We're happy with our partners. We also answer our phone",
        "I'm not going to comment on every meeting somebody sees us walk into",
        "Our focus is on this weekend's race. Anything past that is speculation",
    ]),
    "build_career_win_milestone_news": ("driver", [
        "I know the number. My crew chief won't let me forget the number",
        "I never thought I'd get to one, so you won't hear me complain",
        "When it happens, it happens. I'd just prefer it happened soon",
        "You look at the names around you on that list and it doesn't seem real",
    ]),
    "build_free_agent_watch_news": ("driver", [
        "I'm listening. That's what you do when people are talking",
        "I like where I am. I also like having options",
        "You'll know when I know. And right now, I don't know",
        "My agent has told me to say I'm focused on this weekend. So I'm focused on this weekend",
        "I want to be somewhere I can win. It's not complicated",
    ]),
    "build_multiple_win_season_watch_news": ("driver", [
        "We're not hiding from it. We think we can win the whole thing",
        "Winning makes the coffee taste better on Monday, I'll tell you that",
        "I've been around long enough to know they don't hand it out in the summer",
        "This is what we built the team for",
        "I feel like every week we unload, we've got a shot. You can't ask for more than that",
    ]),
    "build_laps_led_leader_news": ("driver", [
        "The view's pretty good up there. I'd like to see it on the last lap a little more often",
        "Leading laps is nice. They only write down who led the last one",
        "It tells me our cars are fast, and that's half the battle",
        "I like clean air. I'd recommend it to anybody",
    ]),
    "build_endurance_race_preview_news": ("driver:any", [
        "You drink water for three days and you're still thirsty by the halfway point",
        "The race doesn't really start until everybody's worn out",
        "I've lost seven pounds in this race before. It's not a diet I'd recommend",
        "You can't win it in the first three hours, but you can sure lose it",
    ]),
    "build_defending_winner_news": ("driver", [
        "I still have the photo from last year up on my phone. I looked at it this morning",
        "It'd be nice to know what we did last year. I'm kidding. We wrote it all down",
        "Coming back as the winner is fun until the green flag. Then nobody cares",
        "They made me give a speech at the track this week, so I'm already ahead of last year",
    ]),
    "build_pole_streak_news": ("driver", [
        "It's one lap where nobody's in my way. I love it",
        "Now we need to figure out the other few hundred laps",
        "I hold my breath for the whole lap. That's the secret",
        "Good pit stall, clean air and a nice photo. I'll take it every week",
    ]),
    "build_track_record_news": ("driver", [
        "I knew it was quick. I didn't know it was that quick",
        "They'll probably beat it next year, but I'll take it for now",
        "The car was stuck to the ground. I just kept my foot in it",
    ]),
    "build_track_record_watch_news": ("driver", [
        "I don't walk in here expecting to win. OK, maybe I do",
        "Somebody told me about the record in the airport. I've been thinking about it ever since",
        "There's a comfort level here, and I can't really explain it",
        "I'd love to have my name on that list by myself",
    ]),
    "build_small_team_news": ("driver", [
        "There are about twelve people in our shop, and every one of them is grinning today",
        "We don't have what the big guys have. We've got people who won't quit",
        "I hope a few folks in the garage had to look up who we were",
        "That's a win for us. I don't care what the results say",
    ]),
    "build_rnd_result_news": (_TEAM, [
        "It's months of work you never see, and then one Sunday, there it is",
        "The engineers have earned a day off. They won't take it",
    ]),
    "build_sponsor_scheme_news": ("driver", [
        "It looks fast sitting still. Now I've got to hold up my end",
        "I've already had about forty people ask me for the diecast",
        "My nephews say it's the best one yet, and they're tough graders",
    ]),
    "build_crossover_news": ("driver", [
        "Everything I know about driving is about 80 percent right over here. The other 20 will get you in the wall",
        "I wanted to try something that scares me a little. Mission accomplished",
        "People have been really welcoming. We'll see if that lasts once I race them",
    ]),
    "build_penalty_appeal_news": (_TEAM, [
        "We feel strongly enough about it to stand up in front of a panel and say so",
        "We respect the process, and we think the process will get it right",
        "If we didn't think we had a case, we wouldn't be spending the money",
    ]),
    "build_feeder_graduate_news": ("driver", [
        "A year ago I was hauling my own car to the track",
        "I'm trying to soak it all up. I've got a notebook, and it's almost full",
        "Everybody told me the jump was big. They undersold it",
    ]),
    "build_development_breakthrough_news": (_TEAM, [
        "It's not a magic bullet, but it's a good day in the shop",
        "We've been chasing this one for a while",
    ]),
    "build_pole_conversion_news": ("driver", [
        "Fast on Friday doesn't pay much. We're working on the Sunday part",
        "Give me a good starting spot and I like our chances",
        "Starting up front is the easy part. They're all behind you, and they're all mad",
    ]),
    "build_stage_points_news": ("driver", [
        "We race every lap like it's the last one, because the points count the same",
        "I'd trade every one of them for a trophy. But I'll take them",
        "It doesn't make the highlights. It does make the standings",
    ]),
    "build_road_ringer_news": ("driver", [
        "This is the one week I get to be the bad guy",
        "They've all gotten a lot better at this. It isn't the free lunch it used to be",
        "I look forward to right turns more than most people around here",
        "I've had this one marked since the schedule came out",
    ]),
    "build_team_expansion_news": (_TEAM, [
        "We're always looking at what makes the most sense. Nothing's been decided",
        "There's a lot of math in it. I'll leave it at that",
    ]),
    "build_new_investor_news": (_TEAM, [
        "We get calls all the time. Some of them are more interesting than others",
        "I don't comment on rumors, even the fun ones",
    ]),
    "build_manufacturer_drought_news": ("a manufacturer representative", [
        "We've had the speed. We haven't had the finish. It's coming",
        "You can imagine what our Monday meetings are like",
        "Nobody's hiding from it. We've got work to do",
    ]),
    "build_announced_deal_news": ("driver", [
        "It's a relief to have it done. Now I can just go race",
        "I'm grateful to everybody who made it happen. I've got a lot to prove",
        "I couldn't say anything for weeks. My family's been terrible at keeping it quiet",
        "I didn't want to be answering questions about it all fall, so this feels good",
        "They believe in me and I believe in them. It wasn't a long meeting",
        "I can finally stop dodging you guys in the garage",
        "Everybody in that shop feels like family to me. Now let's go win some races",
        "I signed it, I shook some hands and I went right back to the simulator",
    ]),
    "new_ride": ("driver", [
        "It's a relief to have it done. Now I can just go race",
        "I'm grateful to everybody who made it happen. I've got a lot to prove",
        "I couldn't say anything for weeks. My family's been terrible at keeping it quiet",
        "They told me what they're building, and I wanted to be part of it",
        "I've already been by the shop. I'm still learning everybody's name",
        "Somebody's taking a chance on me, and I don't plan on wasting it",
        "New number, new shop, new parking spot. I can't wait to get started",
        "I didn't need much time to think it over",
    ]),
    "build_fastest_lap_news": ("driver", [
        "It's a point. You never know when you'll need one",
        "I had fresh tires, clean air and a bad attitude",
        "It was fun for a lap. I'd like to be fast for all of them",
    ]),
    "build_fan_favorite_moment_news": ("driver", [
        "The fans are why we get to do this. I try to remember that",
        "I sign everything. Somebody handed me a toaster once",
        "I just try to be myself. Some people like it, some people really don't",
        "I was a kid at the fence once, too",
    ]),
    "build_rookie_of_year_battle_news": ("driver", [
        "I'm learning something every lap. Some of those lessons are expensive",
        "The veterans have been pretty patient with me. Mostly",
        "I'm racing people I grew up watching. I still catch myself staring",
    ]),
    "build_retirement_news": ("driver", [
        "I'll know when it's time. It isn't time to talk about it yet",
        "Everybody seems to know my plans but me",
        "I still love it. When I don't, you'll be the first to hear",
        "We've talked about it at home. That's all you're getting out of me",
    ]),
    "build_contract_interest_news": ("driver", [
        "I drive the car and let other people do the talking",
        "I'd like to get it figured out as much as anybody",
        "There's been some back and forth. That's how it goes",
        "I think I've shown what I can do. Now it's a business conversation",
    ]),
    "build_cup_moonlighting_news": ("driver", ["I can't sit still on a Saturday. My family will tell you"]),
    "build_other_series_officiating_news": ("driver", [
        "I'm not going to say what I'm thinking. I've got enough problems",
        "It is what it is. We'll move on and go to the next one",
        "I don't agree with it, but I don't get a vote",
    ]),
    "build_allstar_recap_stories": ("driver", [
        "Nobody remembers who finishes second in this one, so I wasn't going to",
        "It's bragging rights for a year. I plan on using all of them",
        "What a night. I threw everything I had at it",
        "To be in that field is an honor. This is just something else",
    ]),
    "build_hof_ballot_preview_news": ("driver:any", [
        "Those are the people who built this. I hope they all get in",
        "You look at some of those records and you just shake your head",
    ]),
    "build_multicar_internal_rivalry_news": ("driver", [
        "We get along great, right up until they drop the green flag",
        "The first car you want to beat is the one that's built just like yours",
        "I look at that number every Monday. I'd bet I'm not the only one",
        "It makes both of us better. That's the polite answer, and it's also true",
    ]),
    "build_special_scheme_week_news": ("driver", [
        "They showed me the car and I asked if I could keep it",
        "I hope we do it justice. That's a big name to carry around on the door",
        "It's the best-looking weekend of the year, if you ask me",
    ]),
    "build_allstar_week_stories": ("driver:any", [
        "There's no points racing this week. It's money, a trophy and bad decisions",
        "Everybody's a little friendlier on Friday and a lot less friendly on Sunday",
        "It's a fun one. You can take a chance you'd never take in a points race",
        "I don't need any extra motivation. I've seen the size of the check",
    ]),
    "build_season_recap_news_stories": ("driver", [
        "It's been a heck of a year. I'm proud of everybody in our shop",
        "I'm going to sleep for a week, and then I'm going to start thinking about next year",
        "If you'd told me in February it'd go like this, I'd have signed up for it",
        "You don't get to do this by yourself. I've got a lot of people to call",
        "I'll enjoy it when I'm older. Right now, I just want to go again",
    ]),
    "build_prospect_interest_news": ("driver", [
        "I'm just trying to learn something every time I get in the car",
        "I'd love to be on Sundays someday. I've got a lot to do before that",
        "I hear the talk. I also hear my crew chief telling me to hit my marks",
        "If I keep running up front, the rest will take care of itself",
    ]),
    "build_next_gen_prospect_hype_news": ("driver", [
        "It's flattering, but nobody's ever won a race because of a list",
        "My family reads all of it. I try not to",
        "I want to get there and stay there. There's a difference",
        "People have been really nice. I'd like to go earn it now",
    ]),
    "build_teammate_order_news": ("driver", ["We push each other. Some weeks it's more fun than others"]),
}

# Stories whose only quotes come from unnamed people in the garage also get
# one from a driver in this week's race.
RACE_WEEK_STORIES = ("build_car_setup_tech_news", "build_additional_realistic_news", "build_upcoming_race_news",
                     "build_weather_forecast_news")
TEAM_QUOTES = [
    "Everybody in our shop's pulling the same way right now",
    "We're closer than people think. I'd like to go prove it",
    "I sit in on the meetings, and I promise you nobody's satisfied",
    "I just need them to tell me what they need from me, and I'll do it",
    "I'd put our people up against anybody's",
    "You can feel a little buzz in the shop this week",
]
RACE_WEEK_QUOTES = [
    "I like this place. It doesn't always like me back, but I like it",
    "We've got a plan. Everybody's got a plan until about lap 20",
    "It's a track where you have to be patient, and I'm working on that",
    "I feel good about what we're bringing. Ask me again on Sunday night",
    "You can't win it on Friday, but you can get yourself in a hole",
    "We were better than our finish the last time we were here",
    "I've been watching old races all week. My family's sick of it",
    "If we qualify well, look out. If we don't, pack a lunch",
    "The guys have worked really hard on this one. I'd love to give them a good day",
    "Every week's a new puzzle. This one has a few pieces missing",
]

EVENT_QUOTES = {
    "winner": [
        "What a race car. I can't say enough about these guys",
        "We had to work for that one. I'm worn out",
        "That was a lot of fun. I'd like to do it again next week",
        "I hope they've got something cold waiting for me back at the hauler",
        "I kept telling myself to breathe those last ten laps",
        "The car was good when we unloaded, and it just kept getting better",
        "Everybody did their job today. I tried not to mess it up",
        "You never know when you'll get another one, so we're going to enjoy it",
        "I love this place. I love it a lot more today",
        "We've had some rough Mondays in the shop. This one's going to be a good one",
        "Somebody tell my crew chief he can stop yelling now",
        "We put ourselves in position and it finally went our way at the end",
        "I could hear the crowd over the engine. That doesn't happen very often",
        "They gave me a great car and a great pit stop, and I took it from there",
        "I looked up at the pylon and saw our number on top. It doesn't get old",
        "It wasn't pretty all day, but it was pretty when it counted",
    ],
    "from_back": [
        "I got a good look at every car in the field today",
        "I figured we'd be lucky to get a top ten out of it",
        "When you start that far back, you've got nowhere to go but forward",
        "I just kept picking them off. After a while, there weren't any left",
        "Qualifying's overrated. I'm kidding. Please let us qualify better next week",
    ],
    "suspended_off_track": [
        "I let a lot of people down, and I'm sorry",
        "I've got some things to work on, and I'm going to work on them",
        "I'm not going to make excuses. I'll take what's coming to me",
        "I understand why they did it. I'll be better",
    ],
    "photo_win": [
        "I didn't know who won until my spotter started screaming",
        "I leaned forward at the line. I don't know if it helped, but I'm telling everybody it did",
        "I looked over and all I could see was door numbers",
        "Somebody told me the margin and I asked them to say it again",
        "I was already practicing my second-place speech",
        "That's a few inches after all those miles. This sport's crazy",
    ],
    "photo_lose": [
        "If we'd had a longer front bumper, we'd be having a different conversation",
        "I'm going to see that finish every time I close my eyes",
        "I thought we had it. I really thought we had it",
        "It's a great finish for the fans. It's a lousy one for me",
        "One more foot and it's ours",
        "I don't know what else I could've done. That's what's going to drive me nuts",
    ],
    "pass_win": [
        "I figured I'd rather wreck trying than ride around in second",
        "I had one shot saved up, and I used it",
        "I saw a hole and I went for it. You don't get many chances like that",
        "I waited and waited, and then there wasn't any more waiting to do",
        "My heart's still going about 200 miles an hour",
        "They only pay you for leading the last lap, and I led about half of it",
    ],
    "pass_lose": [
        "I did everything right until the last corner",
        "I could see it coming and there wasn't a thing I could do about it",
        "I should've blocked harder. I won't make that mistake again",
        "Good move. I hate it, but it was a good move",
        "We had it won. That's a long ride home",
    ],
    "gift_win": [
        "I'll be honest, I thought we were running for second",
        "I hate it for them, but I'm not giving it back",
        "You've got to finish the last lap. I've lost enough of these to know how it feels",
        "I came through the smoke and there was nobody in front of me",
    ],
    "gift_lose": [
        "A half a lap. That's all we needed",
        "I had the race won and I'm walking back to the hauler. You tell me how I feel",
        "I don't want to talk to anybody for a while",
        "There's nothing I can say that'll make it feel any better",
    ],
    "yellow_win": [
        "I'd rather race for it, but I'll take it",
        "I saw the lights come on and I just started yelling",
        "You put yourself in position and sometimes that's enough",
        "Nobody ever gave a trophy back because of a caution",
    ],
    "flip": [
        "I remember seeing sky, then grass, then sky again",
        "I'm fine. My ears are ringing and my mom has called nine times, but I'm fine",
        "The safety equipment did its job. I'm sore, but I'm OK",
        "You just let go of the wheel, pull your arms in and wait for it to stop",
        "It got real quiet for a second, and I knew that wasn't good",
        "I want to thank everybody who builds these cars. I get to go home tonight because of them",
        "I'd like to not do that again",
        "The first thing I did was wiggle my toes. The second thing I did was say thank you",
        "It feels like it lasts about an hour. Then it stops and you're hanging there",
        "I'd rate the view a two out of ten",
        "I've already watched it. It looked worse than it felt, but not by much",
    ],
    "big_one": [
        "It was just smoke. You pick a lane and you pray",
        "I had nowhere to go. Nobody did",
        "You know it's coming here. You just hope you're in front of it",
        "I got hit from every side, including a couple I didn't know I had",
        "Somebody made a mistake, and a lot of people paid for it",
        "We had a really good car. Now we've got a really good pile of parts",
        "I saw one car go sideways, and then it was a parking lot",
        "I thought I had it missed. I was about one car short",
        "The spotter said go low, so I went low, and so did everybody else",
        "I'm OK. The car's not, but I am",
        "It's a shame. We were just riding around, waiting for the end",
        "Everybody's in a hurry and there's only so much racetrack",
        "I don't know who started it. I only know who finished it, and it was the wall",
        "That's just part of coming here. It doesn't make it any more fun",
        "One second I'm in the draft, and the next I'm looking at somebody's oil pan",
    ],
    "fight": [
        "We had a conversation. It got a little loud",
        "I said what I needed to say",
        "I'm not proud of it, but I'm not sorry, either",
        "Everybody's brave until the helmet comes off",
        "I respect the driver. I don't respect what happened out there",
        "It's over as far as I'm concerned. I can't speak for anybody else",
        "You work all week for this, and then somebody takes it from you. Yeah, I was mad",
    ],
    "fight_other": [
        "I've got nothing to hide. I'll be right here if anybody wants to talk again",
        "I don't know what that was about. I raced hard, and that's my job",
        "I'll let the video speak for itself",
        "If that's how it's going to be, that's how it's going to be",
        "I went over to explain, and it didn't go great",
    ],
    "first_win": [
        "I've dreamed about this since I was in a go-kart, and I still wasn't ready for it",
        "I'm not going to cry. OK, I might cry",
        "I don't care what happens tomorrow. I'm a Cup Series winner, and they can't take it back",
        "Everybody who ever loaned me a tire or a couch, this is yours, too",
        "I kept waiting for somebody to pass me, and nobody did",
        "I missed the entrance to Victory Lane. I didn't know where it was",
    ],
    "upset": [
        "I don't think anybody had us on their list. That's all right. We had us on ours",
        "People counted us out a long time ago. I hope they were watching",
        "You keep showing up, and every once in a while, you get one",
        "There are going to be some torn-up betting slips tonight",
        "This one's for everybody in our shop who kept believing it",
    ],
    "injury": [
        "I'm disappointed, but I'm going to listen to the doctors. My family's making sure of it",
        "It could have been a lot worse. I'll be back",
        "Thanks for all the messages. I've got plenty of time to read them now",
        "The hardest part's going to be watching somebody else drive my car",
        "I'm sore, I'm mad and I'm going to be fine. In that order",
    ],
    "career_over": [
        "It's not how I wanted to go out, but I get to go home to my family. I'll take that trade",
        "I got to do the thing I loved for a living. Not many people can say that",
        "I'm going to miss it every single day",
    ],
    "suspended": [
        "I got mad and I made a bad decision. I'll own it",
        "I don't agree with it, but it's their sandbox",
        "I've said everything I'm going to say about it to the people I needed to say it to",
        "I'll serve it and I'll be back",
        "I raced hard. I guess I raced too hard",
    ],
    "victim": [
        "I'm just glad I'm standing here talking to you",
        "I've got no problem with hard racing. That wasn't it",
        "NASCAR did what it had to do",
        "I'd like to move on. I'll have a harder time forgetting it",
    ],
    "overtime": [
        "You think you've got it, and then the caution comes out and you've got to win it all over again",
        "You never know what you're going to get on those restarts. We got a good jump, and that was it",
        "I aged about five years in those last laps",
        "I was yelling at everybody to stop wrecking",
    ],
    "dq": [
        "I drove my tail off for that, and now it's like it never happened",
        "I trust my guys. We'll find out what happened",
        "I'm not going to say what I'm thinking. I've got enough problems",
    ],
}

_CLOSE = ".,?!"


def _norm(text):
    return str(text or "").replace("\u2019", "'")


def pick_fresh(options, recent=""):
    """One of these, leaving out any that were in the news lately (recent is
    the text of the latest editions) while there's still another choice."""
    if not options:
        return None

    def used(option):
        parts = option if isinstance(option, tuple) else (option,)
        return any(_norm(p).strip(" ,.") in recent for p in parts)
    fresh = [o for o in options if not used(o)]
    return random.choice(fresh or list(options))


def quote_paragraph(quote, speaker, verb="said"):
    """“We had it won,” Bell said."""
    quote = quote.strip()
    return f"\u201c{quote}{'' if quote[-1] in '?!' else ','}\u201d {speaker} {verb}."


_VERSION_RES = None


def _versions():
    global _VERSION_RES
    if _VERSION_RES is None:
        _VERSION_RES = [(key, versions) for key, versions in QUOTE_VERSIONS if versions]
    return _VERSION_RES


_WORDS = ({"S": "He", "s": "he", "o": "him", "p": "his"}, {"S": "She", "s": "she", "o": "her", "p": "her"})


def _fill(text, words):
    for key, word in words.items():
        text = text.replace("{" + key + "}", word)
    return text


def _gendered(text):
    """A match for one of the entries written with {S}, {s}, {o} or {p}."""
    for key, versions in _versions():
        if "{" not in key:
            continue
        for words in _WORDS:
            if text.startswith(_fill(key, words)):
                return key, [tuple(_fill(p, words) for p in v) if isinstance(v, tuple) else _fill(v, words) for v in versions]
    return None


_SPAN = re.compile("\u201c([^\u201d]*)\u201d")


def vary_quotes(article, recent=""):
    """The article with each quote QUOTE_VERSIONS knows swapped for one of
    its versions (or left as it was: the original is one of the choices)."""
    if not article or "\u201c" not in article:
        return article
    out = []
    for para in article.split("\n\n"):
        spans = list(_SPAN.finditer(para))
        swaps = {}
        i = 0
        while i < len(spans):
            text = _norm(spans[i].group(1))
            hit = next(((k, v) for k, v in _versions() if text.startswith(k)), None) or _gendered(text)
            if not hit:
                i += 1
                continue
            size = len(hit[1][0]) if isinstance(hit[1][0], tuple) else 1
            group = spans[i:i + size]
            i += size
            if len(group) < size:
                continue
            original = tuple(_norm(s.group(1)) for s in group)
            chosen = pick_fresh([original if size > 1 else original[0]] + hit[1], recent)
            parts = chosen if isinstance(chosen, tuple) else (chosen,)
            if parts == original:
                continue
            for span, new in zip(group, parts):
                old_end = span.group(1).rstrip()[-1:]
                new = new.strip()
                if new[-1] in "?!":
                    pass
                elif old_end in ",":
                    new = new.rstrip(",.") + ","
                else:
                    new = new.rstrip(",.") + "."
                # A second half that follows "said," carries on the sentence;
                # after "said." it starts a new one.
                before = para[:span.start()].rstrip()[-1:]
                if before == "." or not before:
                    new = new[0].upper() + new[1:]
                swaps[span.span()] = f"\u201c{new}\u201d"
        for (start, end), new in sorted(swaps.items(), reverse=True):
            para = para[:start] + new + para[end:]
        out.append(para)
    return "\n\n".join(out)


def quoted_by_name(article, names):
    """Does anybody in names (last names) speak in this article?"""
    for para in (article or "").split("\n\n"):
        if "\u201c" in para and any(n and n in _SPAN.sub("", para) for n in names):
            return True
    return False
