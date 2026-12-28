// Which trophy each race has. Their pictures are in src/trophies, made from 3D
// models (tools/trophy-models): all original designs (Dover's, Daytona's and
// the champion's are our own, not the tracks' real ones).

// Every race has a trophy of its own: no two look alike.
const BY_RACE = {
  "Daytona 500": "daytona500",
  "World 600": "world600",
  "Brickyard 400": "brickyard400",
  "Southern 500": "southern500",
  "Firecracker 400": "cracker",
  "Atlanta 400": "peach",
  "Georgia 400": "peanut",
  "Texas Grand Prix": "hat",
  "Phoenix 312": "painting",
  "Phoenix 500": "cactus",
  "Las Vegas 400": "belt",
  "Nevada 400": "dice",
  "Darlington 400": "cup",
  "Bristol 500": "sword",
  "Bristol Night Race": "swords",
  "Martinsville 500": "clock",
  "Martinsville 400": "moonclock",
  "Talladega 500": "anvil",
  "Alabama 500": "comet",
  "Texas 400": "boot",
  "Kansas 400": "flower",
  "Kansas City 400": "fountain",
  "Dover 400": "mile",
  "Charlotte 400": "crown",
  "Nashville 400": "guitar",
  "Pocono 400": "eagle",
  "Michigan 400": "nike",
  "Chicagoland 400": "skyline",
  "Iowa 350": "corn",
  "Sonoma 350": "goblet",
  "San Diego Street Race": "anchor",
  "Gateway 300": "arch",
  "Richmond 400": "shield",
  "NASCAR at the Glen": "glass",
  "New Hampshire 301": "lobster",
  "Homestead-Miami 400": "palm",
  "Bowman Gray 400": "football",
  "Freedom Factory 500": "tire",
  "Bristol Dirt Race": "pickaxe",
  "Auto Club 400": "surf",
  "Charlotte ROVAL 400": "starcup",
  "Colorado 400": "mountain",
  "Canadian Tire 245": "leaf",
  "Daytona Beach 300": "umbrella",
  "DuQuoin Dirt Race": "tractor",
  "Eldora Dirt Race": "shovel",
  "Elko 400": "fish",
  "Evergreen 400": "pine",
  "Five Flags 500": "fiveflags",
  "IRP 350": "wheel",
  "Kentucky 400": "horseshoe",
  "Knoxville Dirt Race": "windmill",
  "Los Angeles 400": "clapper",
  "Laguna Seca 250": "corkscrew",
  "Lime Rock 250": "lime",
  "LV Bullring 500": "bull",
  "Madison 400": "milkcan",
  "Mansfield 300": "lantern",
  "Mexico City 250": "pyramid",
  "Mid-Ohio Grand Prix": "propeller",
  "Milwaukee 300": "stein",
  "Montreal 250": "fleur",
  "Fairgrounds 400": "ferris",
  "New Smyrna 400": "shell",
  "North Wilkesboro 450": "jug",
  "Portland 250": "rose",
  "Riverhead 500": "duck",
  "Road America 240": "cheese",
  "Atlanta Grand Prix": "train",
  "Rockingham 400": "gem",
  "Salem 500": "basketball",
  "Sebring 280": "orange",
  "South Boston 400": "banjo",
  "Barber 225": "helmet",
  "Arlington Street Race": "sheriff",
  "Boston Street Race": "lighthouse",
  "Chicago Street Race": "pizza",
  "Denver Street Race": "snowflake",
  "Detroit Street Race": "stoplight",
  "Houston Street Race": "rocket",
  "Long Beach Street Race": "sailboat",
  "NYC Street Race": "apple",
  "Pittsburgh Street Race": "gear",
  "Bay Area Street Race": "bridge",
  "Seattle Street Race": "coffee",
  "St. Pete Street Race": "sunburst",
  "Toronto Street Race": "hockey",
  "D.C. Street Race": "dome",
};
// The same ones by track, for a race that's been renamed (or added).
const BY_TRACK = {
  "Daytona": ["cracker"],
  "Atlanta": ["peach", "peanut"],
  "CoTA": ["hat"],
  "Phoenix": ["painting", "cactus"],
  "Las Vegas": ["belt", "dice"],
  "Darlington": ["cup"],
  "Bristol": ["sword", "swords"],
  "Martinsville": ["clock", "moonclock"],
  "Talladega": ["anvil", "comet"],
  "Texas": ["boot"],
  "Kansas": ["flower", "fountain"],
  "Dover": ["mile"],
  "Charlotte": ["crown"],
  "Nashville": ["guitar"],
  "Pocono": ["eagle"],
  "Michigan": ["nike"],
  "Chicagoland": ["skyline"],
  "Iowa": ["corn"],
  "Sonoma": ["goblet"],
  "San Diego": ["anchor"],
  "Gateway": ["arch"],
  "Richmond": ["shield"],
  "Watkins Glen": ["glass"],
  "New Hampshire": ["lobster"],
  "Homestead-Miami": ["palm"],
  "Bowman Gray": ["football"],
  "Bradenton": ["tire"],
  "Bristol Dirt": ["pickaxe"],
  "California": ["surf"],
  "Charlotte ROVAL": ["starcup"],
  "Colorado": ["mountain"],
  "CTMP": ["leaf"],
  "Daytona RC": ["umbrella"],
  "DuQuoin": ["tractor"],
  "Eldora": ["shovel"],
  "Elko": ["fish"],
  "Evergreen": ["pine"],
  "Five Flags": ["fiveflags"],
  "IRP": ["wheel"],
  "Kentucky": ["horseshoe"],
  "Knoxville": ["windmill"],
  "LA Coliseum": ["clapper"],
  "Laguna Seca": ["corkscrew"],
  "Lime Rock": ["lime"],
  "LV Bullring": ["bull"],
  "Madison": ["milkcan"],
  "Mansfield": ["lantern"],
  "Mexico City": ["pyramid"],
  "Mid-Ohio": ["propeller"],
  "Milwaukee": ["stein"],
  "Montreal": ["fleur"],
  "Nashville Fairgrounds": ["ferris"],
  "New Smyrna": ["shell"],
  "North Wilkesboro": ["jug"],
  "Portland": ["rose"],
  "Riverhead": ["duck"],
  "Road America": ["cheese"],
  "Road Atlanta": ["train"],
  "Rockingham": ["gem"],
  "Salem": ["basketball"],
  "Sebring": ["orange"],
  "South Boston": ["banjo"],
  "Barber": ["helmet"],
  "Arlington": ["sheriff"],
  "Boston": ["lighthouse"],
  "Chicago": ["pizza"],
  "Denver": ["snowflake"],
  "Detroit": ["stoplight"],
  "Houston": ["rocket"],
  "Long Beach": ["sailboat"],
  "New York City": ["apple"],
  "Pittsburgh": ["gear"],
  "San Francisco": ["bridge"],
  "Seattle": ["coffee"],
  "St. Petersburg": ["sunburst"],
  "Toronto": ["hockey"],
  "Washington D.C.": ["dome"],
};
const CROWN_AT = { Daytona: 'daytona500', Charlotte: 'world600', Indianapolis: 'brickyard400', Darlington: 'southern500' };
// Races the player made up: one of the plain ones in a color of its own.
const PLAIN = ['cup', 'shield', 'wheel', 'starcup'];

// The championship's and the exhibition races'.
const BY_ID = {
  champion: 'champion', 'exhibition clash': 'clash', 'exhibition duel1': 'duel1', 'exhibition duel2': 'duel2', 'exhibition open': 'open',
  'exhibition allstar': 'allstar', 'exhibition rally': 'rally', 'exhibition prelude': 'check', 'exhibition six_hours': 'stopwatch', 'exhibition manufacturers': 'wrench',
};

/**
 * What each of a case's trophies looks like: gives every one of `races` a
 * `look` ({shape, tint}), with no two the same. Races with a trophy of their
 * own always get it; a renamed race takes its track's if nobody has it, and
 * anything else gets a plain one in a color no other race is using.
 */
export function dressTrophies(races) {
  const used = new Set();
  const take = (race, shape, tint = null) => { used.add(`${shape}/${tint}`); race.look = { shape, tint }; };
  const free = (shape) => !used.has(`${shape}/null`);
  const waiting = [];
  races.forEach((r) => {
    const own = BY_ID[r.id] || BY_RACE[r.race];
    if (own && free(own)) take(r, own); else waiting.push(r);
  });
  // (By name, so a race keeps its trophy as the schedule changes around it.)
  waiting.sort((a, b) => (a.race < b.race ? -1 : 1)).forEach((r) => {
    const local = [r.crown && CROWN_AT[r.track], ...(BY_TRACK[r.track] || [])].filter(Boolean);
    const spare = local.find((shape) => free(shape));
    if (spare) { take(r, spare); return; }
    const seed = [...String(r.race)].reduce((n, c) => (n * 31 + c.charCodeAt(0)) % 9973, 7);
    const shape = local[0] && !['daytona500', 'world600', 'brickyard400', 'southern500'].includes(local[0]) ? local[0] : PLAIN[seed % PLAIN.length];
    for (let i = 0; ; i += 1) {
      const tint = ((seed + i * 5) % 24) * 15 + Math.floor(i / 24) * 4;
      if (!used.has(`${shape}/${tint}`)) { take(r, shape, tint); return; }
    }
  });
  return races;
}
