# Street Circuit Builder

Draw a box on any city and get a Formula 1 street circuit built on its real streets. The app checks the circuit against FIA track rules, simulates a full Grand Prix on it with the 2026 grid, and finds the calendar circuit it most resembles.

**Try it:** https://leonardwzhu.github.io/f1-street-circuit/

It's one HTML file with no build step and no API keys. Open `index.html` in a browser, or use the link above.

## What it does

### Circuit
- Search for any city, neighbourhood or address, or type coordinates (`48.85, 2.35`). Pick a result and a circuit is built on the streets around it. You can also draw your own box, use the current map view, or pick from the city list. Press `/` to jump to the search box.
- Downloads the drivable streets inside your box from OpenStreetMap, using the Overpass API.
- Tries over a thousand candidate loops per second, using A* routing through the street network, then keeps the best 12.
- A loop scores higher when it:
  - is close to your target lap length
  - has the number of turns you set with the **Turns** slider (8–24; *Any* lets the streets decide, about one corner every 300 m). Asking for more turns than the length usually brings sends more laps through side-street districts; asking for fewer keeps them on the main roads. The FIA checks show how close the chosen layout came. The setting is saved in the link (`&t=`), and greyed out for real circuits
  - mostly uses main roads, and prefers ones that curve: a bending road makes the medium and fast corners that a grid of junctions can't
  - is interesting to drive: about a quarter of the lap spent cornering, plenty of medium and fast corners, and not much more than 60% of the lap on long straights
  - has a real circuit's shape: one that folds back on itself, rather than a convex blob or triangle of boulevards (the lap's area against its convex outline: Monaco is about a third, Singapore a half, a boulevard triangle nearly all)
  - flows: corners that link into each other (esses, chicanes, one corner feeding the next), fast sweepers, and heavy braking zones at the end of long straights for overtaking
  - avoids a lap of city blocks: too many right-angle junction corners, or brake–short burst–brake sequences round a block
  - has a mix of slow, medium and fast corners, and both left and right turns
  - has no self-crossings (a real circuit that crosses itself, like Suzuka, gets a flyover)
- The scoring is tuned against the real circuits in the app. Scored at their own lengths, Singapore, Jeddah, Madrid, Las Vegas and the rest come out above a typical generated lap. On six test cities, the top layouts went from 15% to 19% of the lap in corners, from 3 to 5 medium or fast corners, and from 68% to 58% on long straights. The real street circuits average 23%, 6 and 60%.
- Junction corners on generated laps are rounded across the whole junction, as a street circuit's kerbs and run-off do, rather than following the kerb line. Buildings on the inside of a corner are left out of the 3D view.
- Now and then it routes through a patch of side streets for a short technical section (several corners close together). It avoids long runs of side streets, side streets with no corners, and single-lane alleys.
- FIA rules are applied, not just checked:
  - Grade 1 limits are close to hard rules in the scoring: lap length 3.5–7 km, longest straight under 2 km, no level crossings.
  - The track is at least 12 m wide everywhere and 15 m on the grid and run to Turn 1. Narrower streets are widened by taking in the parking lanes and pavements, with the barriers at the building line, as street circuits do. The panel says how much of the lap needed it.
  - Design guidelines: the grid fits and there's at least 250 m to Turn 1.
- Draws kerbs, sectors, DRS zones, a pit lane, the start line and numbered turns.
- Works out a minimum-curvature racing line: wide on entry, the inside kerb at the apex, wide on exit, using the whole of the real road. The line is solved around a smoothed reference path and measured against the actual road edges, so at a square junction it cuts across the inside corner as a driver would. Hairpins tighter than an F1 car can steer (about 9 m radius) are widened, as organisers do, and layouts with near-reversals at street forks are avoided. A 2026-spec car model then drives it for the speed trace, pole lap time and corner speeds:
  - 800 kg, 700 kW at the wheels;
  - downforce and drag that grow with speed;
  - tyres that lose some grip as the load on them rises;
  - one friction ellipse shared by cornering, braking and traction, so the car can't brake or accelerate fully while it's cornering hard;
  - DRS cuts drag and downforce on the DRS straights.

  On street layouts this gives average speeds around 195–220 km/h, about 340 km/h at the end of the straights (about 350 with DRS), braking up to about 6 G and cornering up to about 5–6 G.
- Exports the circuit as GeoJSON or GPX.

### Real F1 circuits
- Pick any 2026 calendar venue, or Bahrain and Jeddah, from **Real F1 circuits…**. You get the real layout with its real start line and pit side, plus the lap model, race simulation and onboard view.
- Street circuits (Monaco, Baku, Singapore, Las Vegas and others) keep walls right at the track edge. Permanent circuits get grass, asphalt run-off on the outside of corners, and walls set further back. The pit straight keeps its pit wall close to the track.
- Track match compares a real circuit with its own calendar entry, so race predictions use that venue's 2026 results.
- Links to a real circuit look like `#c=mc-1929`.
- On a real circuit the start line is where the line really is, and the pit lane is on the correct side, with its entry and exit where the real ones are (both from OpenStreetMap's raceway data, checked to within a few metres). The garages sit along the stretch of lane around the line. Where OpenStreetMap has no pit lane (Albert Park, Shanghai, Montréal, Monaco, Jeddah), the lane runs a standard length along the start straight.

### Race
- A full Grand Prix of about 305 km with the 2026 grid, driven rather than scored: all 22 cars are simulated on the track at once, a quarter of a second at a time.
  - Each car follows its own speed profile on the racing line (the same car physics as the pole lap), set by its pace, its tyres (wear, and a cliff past their life) and its fuel load. It never goes faster than the grip allows: it starts braking for a corner in time, with the brakes the car really has at that speed (about 6 G from 330 km/h, much less at low speed, where there's little downforce). No two corners are driven quite alike.
  - The tow on the straights (less drag within about half a second) and dirty air in the corners (less grip within about a second, worst in fast corners), so cars close up on the straights and drop back in the corners, as they do.
  - DRS opens only for a car within a second of the one ahead at the start of a zone, from lap 3 and two laps after a restart.
  - A pass is set up on the straight (pull out of the tow, get alongside) and settled at the braking point: late on the brakes up the inside, or back out and tuck in. The car ahead covers the inside half the time. A much quicker car (fresher tyres) can try a late dive from further back. Through the corners the attacker can get alongside but not by, until it wins the move under braking. Lapped cars move over under blue flags.
  - Pressure: a car with another within about 0.7 s behind it for corner after corner makes more mistakes. Small ones too: a slide on the way out of a corner, a moment running wide, worth a few tenths.
  - The standing start: reaction times, wheelspin and the odd bogged-down launch, two by two to Turn 1, where cars side by side fight for the corner.
  - Lock-ups that run wide, spins and crashes happen at the apex, at a place on the track, with contact now and then in a late-braking move. A crash brings out the safety car or the VSC: the safety car joins ahead of the leader, the field queues up behind it, and it pulls into the pit lane before the restart.
  - Pit stops down the pit lane at 80 km/h, with the stop in the team's own box (and now and then a slow one), and drivers pit early under a safety car. A car whose tyres have gone off stops again when fresh tyres would win back more than the stop costs.
  - Calibrated against real races: about 10 to 25 passes a race at Monaco, Singapore, Zandvoort, Silverstone and the Hungaroring (a few of them on the first lap), about 50 at Baku and Monza and 65 at Las Vegas; green-flag race laps a few per cent slower than pole; 1 to 2 retirements and under one safety car a race.
- An animated replay on the map with a live leaderboard.
- Overtaking hotspots: each corner's passes per race after the first lap, averaged over 40 more simulated races, run on background threads so the page stays smooth.
- Results with points, a lap chart, every driver's tyre strategy, and a race log you can filter.

### Onboard view
- **Onboard lap** (Circuit tab) is a qualifying run from the driver's seat. The car starts in its garage, rolls out down the pit lane at 80 km/h and does an out lap, then timed flying laps (the HUD shows the lap and your best). Press **Box** and the car comes in at the next pit entry, stops in its box and is pushed back into the garage; **Go out again** sends it out once more. While the car is in the garage, outside cameras look in from just inside the door. The garage is kitted out like a real team's: the car sits in tyre blankets with their cables, cooling units blow air down orange ducts into the sidepods and a hose from the gantry feeds the airbox, and the umbilical is plugged in. Around it are timing and telemetry screens on the gantry, the engineers' desk, blanketed tyre sets on trolleys and stacks of spare compounds, tool cabinets, a spare front wing, wheel guns and jacks, and the crew in team kit under the team's name and partner boards. The ducts and blankets come off before the car rolls out. Leaving the pit exit, the car keeps to the pit side of the track and moves across to the racing line gradually over a few hundred metres, and on the way in it eases over to the pit side before the entry road, so it never snaps onto or off the line. **Onboard with the leader** (Race tab) rides along in the race replay with any driver you pick.
- **Day or night**: a picker in the onboard controls sets the time of day, or matches the light/dark theme. The scene is rebuilt in the new light without stopping the replay, and the choice is remembered.
- **Floodlit night races**: at night the circuit is lit like Singapore, Las Vegas or Bahrain. Floodlight poles every 20 m on both sides carry lamp banks over the track, with a glow around each one. The track, kerbs, lines and barriers are lit far brighter than the city, and a light above the camera's car keeps the cars bright too. The side streets, pavements and buildings stay dark, apart from their street lamps and lit windows, so the track stands out.
- A 3D scene built with three.js and dressed like an F1 street circuit:
  - the real road: its true corners (only lightly rounded, so a 90° junction stays a junction) and its real width, narrowing and widening with the street
  - worn city asphalt with repair patches, sealed cracks and manhole covers, and the street's own markings: centre line (double yellow in North America), lane lines from the mapped lane count, and zebra crossings at junctions
  - no pavements on the track: flush asphalt run-off with white track-limit lines, and concrete walls 1 m off the road edge, so the car brushes them on the way out of a corner; the pavement runs behind the walls
  - red and white kerbs laid along the road edge where the racing line uses them, with the car's wheels riding over them
  - concrete barriers covered in advertising, a lower, see-through debris fence with posts, and energy-absorbing barriers where an overshooting car would hit: TecPro at slow corners, strapped tyre walls at faster ones, reaching further past the apex the faster the entry
  - escape roads on street circuits: where a side street carries straight on from the outside of a hard braking zone, the wall opens and the street becomes the run-off, walled along its kerbs, cleared of parked cars and ending in a TecPro stack. On a surveyed circuit with no street map, slow corners after long straights get a purpose-built escape lane instead (as at Baku's turns 1 and 3)
  - permanent circuits laid out like a modern Grade 1 track: about 9 m of grass beside the straights, and run-off on the outside of each corner as deep as its entry speed needs (around 20 m at a hairpin, 40 m and more after a fast straight), limited where another part of the lap is close. A strip of asphalt runs beyond the white line all round; slow hairpins and fast sweepers get asphalt run-off and medium-speed corners get gravel traps. Steel Armco guardrail with a tall catch fence stands behind the grass, with concrete only where the barrier is close, as along the pit straight
  - each surface in its own material, at the same scale and in the same light so the circuit reads as one place: on a permanent circuit the racing surface is dark, fine asphalt with rubber laid down along the lap (continuing a couple of metres past the white line); asphalt run-off is paler and coarser, with a strip of green paint along its inner edge; gravel traps are sand-coloured; and the grass is mown in stripes that follow the track. The pit lane is smooth asphalt a shade lighter than the track, with concrete slabs in front of the garages under the painted team boxes
  - the land round the circuit: on a permanent circuit the mapped fields and parks share the ground's green, stands of trees and hedgerows fill the open ground (kept 25 m clear of the track and run-off, and off buildings and water), and low wooded hills sit in the haze on the horizon; round a street circuit the horizon is a faint city skyline
  - wear and detail on the track: rubber and skid marks into each heavy braking zone, marbles off the racing line through corners, painted numbers in the grid boxes, and a pit building with clad back walls, roller doors and plant on the roof
  - the pit lane is laid in the track's own asphalt, and the cars stand on the road surface rather than sunk into it
  - laid out to the FIA's circuit rules (Appendix O to the International Sporting Code) and the 2026 F1 Sporting Regulations: at least 12 m of track and 15 m from the grid to the exit of Turn 1, narrowing no faster than 1 m in 20 m; 8 m of grid per car; a pit lane over 12 m wide whose fast lane, next to the pit wall, is 3.5 m; triple-rail Armco with no gap over 4 cm; wall advertising split at the 4 m block joints; brake boards at least 3 m off the edge in a run-off (otherwise behind the wall); turn boards, marshal posts, signs and the start gantry's legs at least 1 m behind the barrier, with the gantry 6.45 m clear of the road; the pit exit light on the pit wall
  - marshal posts about every 250 m, each with a digital flag panel on a post above the barrier
  - roofed, stepped grandstands with seated crowds; a two-storey pit building with open garages under team headers, a glass upper floor, painted pit boxes and pit-wall stands; banner gantries over the straights
  - the grid, the start lights, turn boards showing the turn number and the real street it is on, and brake boards
- The real city around the track, from OpenStreetMap:
  - buildings up to 200 m away, using their mapped footprints and heights. Walls take the mapped colour or material where there is one, otherwise a colour that fits the region (Paris limestone, London and New York brick, Mediterranean ochre and terracotta, and so on), with glass and concrete for towers. Clean window rows by the floor, shopfronts at street level, lit windows at night, and thin outlines on every edge so each building reads clearly
  - the real traffic lights and road signs from OpenStreetMap (stop, give way, speed limit, no entry, pedestrian crossing), on the kerb of the road they stand on for the local side of driving, facing the traffic they are for. Lights beside the circuit flash amber, as on a closed road; lights on the side streets run red, amber, green
  - landmarks in their mapped shape: building parts (arches, towers, spires, domes) and roof shapes such as domes, spires and the pitched roofs of houses. Churches, monuments and other landmarks stand out in warm stone (or their mapped colour) and a name floating above them. Attractions and churches up to 500 m away load in the background, so they're on the skyline.
  - the real shops, cafés, restaurants, bars, banks and pharmacies along the track, with their names on signs above their own shopfronts
  - a street-name plate on a post at every junction with a named side street, in the local style (blue and green in France, green in North America, white in the UK)
  - the side streets that aren't part of the track, still as ordinary streets: asphalt with centre lines, raised pavements with kerbs that turn the corner at each junction, zebra crossings, and cars parked along the wider ones
  - paved ground between the streets and buildings in a city, grass at a permanent circuit
  - mapped street trees, tree rows, parks, grass, woods and rivers
  - street lamps along the track
- Real elevation: the road, walls, cars, side streets, buildings and trees sit on the real terrain, so hills and drops show up. The ground is brought level with the road beside the track, so the circuit never floats; where the land has to fall away (a bridge, or a lower part of the lap alongside) the road stands on a concrete retaining wall. The car pitches with the gradient, and the HUD shows height above sea level and the current gradient.
- A clean track, always: nothing from the city ever shows on the racing surface.
  - The ground, parks, grass, water and side streets are cut away along the whole track corridor out to the barriers, so no grass, pavement or kerb pokes through the asphalt, even where the terrain or a park polygon would rise above the road.
  - Buildings are kept off the track along every wall, not just at their corners, and turn boards, street lamps and the pavement behind the barriers are left out wherever another part of the circuit runs close by.
  - Where the lap runs back alongside itself (the two carriageways of one avenue, as at Baku), each side is narrowed just enough that a single barrier line fits between them.
- Bridges, flyovers and tunnels:
  - Mapped bridges on the lap are held level between their ends, with a deck edge, an underside and piers down to the ground or river below. Rivers and lakes lie level at their lowest bank.
  - Where a lap crosses itself, the straighter road is lifted onto a 7.5 m flyover with ramps no steeper than 7%, so the other part of the track runs underneath, as at Suzuka.
  - A side-street bridge that crosses the track is carried over it at a safe height; tunnels and underground roads are never used for the lap.
- The car follows the racing line, and you can see it as a darker rubbered strip on the road. Brake boards stand before the heavy stops.
- The camera moves with the car: it leans with cornering G, dips under braking, widens its view with speed, and shakes over the kerbs.
- Engine sound made in the browser from the combustion pulses of a 1.6 L V6 (six firings every two turns of the crank, none quite alike), through the exhaust's resonances: the rasp on full throttle, the duller note and exhaust pops on the overrun, the ignition-cut crack on upshifts and blips on downshifts, a turbo whistle and the whine of the hybrid's electric motor. In the cockpit you hear the intake roar, kerbs, tyres and wind; from the chase and TV cameras the car is placed in stereo, quieter and duller with distance, with an echo off the walls of the street. The three nearest cars have their own engines, so you hear them come alongside, and they rise and drop in pitch (Doppler) as they go past.
- Afternoon sunlight with real-time shadows from cars, walls, fences, buildings and trees, a sky with haze around the sun, and glossy car paint that reflects the sky. If a device can't keep up, shadows switch off automatically.
- The cockpit, T-cam, front-wing and rear-facing cameras are fixed to the car's body, so they dive, roll and vibrate with it like real onboard footage. In the cockpit view the driver's head also turns towards the apex and is pushed around by g-forces.
- Six cameras: cockpit, T-cam above the airbox, front-wing cam, rear-facing cam, chase cam, and a TV broadcast mode. The broadcast cuts between trackside cameras that pan and zoom with the car and a helicopter shot.
- The cockpit camera sits where the driver's eyes are, low in the tub just above the cockpit rim, with a natural field of view: the front tyres and mirrors either side and the wheel in front. It has a working steering wheel in the driver's gloved hands. It turns with the car, about a quarter turn at a hairpin. The shift lights fill green, red and blue with the revs and flash at the limit, and the paddles flick on every gear change. The thumbs press the DRS button as the flap opens and the pit limiter at the pit lane, and click the brake-balance rotary forward for big stops. The screen shows position, lap, gear, speed, lap time, battery charge, brake balance and the tyre, with PIT LIMITER, BOX BOX, safety car and DRS alerts. In this view the rest of the HUD moves to a narrow column on the right.
- The cars follow a smooth curve through the racing line and take a slip angle in corners: the body points a little into the turn, more at low speed where there's less downforce, and the rear steps out on the throttle out of slow corners, with the front wheels counter-steering.
- The cars move on their suspension: the nose dives under braking, the body squats under power, rolls in corners, sinks with downforce at speed, and jolts over kerbs. The front wheels steer through the real angle for the corner and the car's 3.6 m wheelbase.
- Each car is a low-poly F1 model (made in Blender and packed into the page), painted in its team's livery, with the race number on the nose and the driver's helmet, with its dark visor, in the cockpit. Its panels are smoothed where they curve and kept sharp at the edges, and the front tyres are narrower than the rears, as on the real car. Each wheel turns about its own axle (taken from the model's sidewall ring) and spins at road speed, and the front pair steer about their centres. Each corner has upper and lower wishbones, a pushrod and a track rod running from the wheel to the chassis; they stay fixed to the wheels while the body dives, squats and rolls on its springs. The rear wing has a main plane and a flap above it. When the driver opens DRS on a straight, the flap swings up flat about its trailing edge and opens the slot between them; it shuts again under braking. The ring on each tyre's sidewall shows the compound it is on. The red rear light works as on a real car: it flashes five times a second with the pit limiter on in the pit lane and while the car harvests energy under braking, and it is dark otherwise. The halo is left out of the cockpit view so it doesn't fill the windscreen. If the model can't be read, the older car built in code takes its place.
- Race replays play out in 3D like a real Grand Prix:
  - a standing start from a staggered grid, with the five start lights going out;
  - every car at the speed it really did at that moment in the simulation, so a pass happens where it happened: the attacker in the tow, then alongside, then ahead under braking;
  - the body dives, squats and rolls with what that car is really doing, braking behind another car included, not with an ideal lap;
  - every driver on a slightly different line, wandering off it on the straights; a car with another close behind covers the inside before the braking point, and the one behind looks out of the tow;
  - sparks off the plank at top speed, over the bumpy patches (the same patches for every car) and as the nose dives at the braking points;
  - smoke from a locked front tyre on the way into a corner, after which the car runs wide; the rear stepping out in a slide and the driver catching it; tyre smoke in spins and wheelspin at the start; sparks and dust when a car hits the wall;
  - spins that turn the car round and rejoin, crashes that go off into the barrier and stay there until the marshals clear them, and cars that pull off with a failure;
  - the DRS flap opens only for a car that has DRS;
  - pit stops driven down the pit lane: the car brakes into its box, stops and pulls away, and follows the pit entry road off the track and the exit road back onto it;
  - a pit lane on every circuit: an entry road that branches off the track edge with its own wall and the white line drivers keep to, the fast lane past the boxes and garages, and an exit road merging back. The track wall opens where the roads cross it, and a TecPro nose sits where the pit wall starts. The pit building is as deep as the space behind it allows, side streets are kept out of it, and one garage is open and fully equipped for the onboard car;
  - pit roads laid out as the FIA defines them (F1 Sporting Regulations B1.7): an entry road from the track to the start of the 80 km/h pit lane, the pit lane past the garages, and an exit road back to the track. The entry road is long enough to brake from the speed at which a car leaves the track down to 80 km/h at 2 g, off the racing line; the exit road long enough to get back up to the speed of the cars it rejoins. The bends off and onto the track are gentle enough to take at the track's speed there at under 1.5 g. White speed-limit lines cross the lane where the 80 km/h zone starts and ends, and a red/green light stands at the end of the pit lane. On a generated circuit the lane starts at least 180 m after the last corner and rejoins at least 180 m before Turn 1's braking point; where Turn 1 comes too soon, the exit road runs on past it and rejoins after it, as at Monaco or Baku. A real circuit keeps its surveyed entry and exit, with the lengths shared out inside them, so a short surveyed lane like Silverstone's has shorter entry and exit roads than the ideal
  - grid boxes painted exactly where the cars line up: two columns either side of the middle of the road, 8 m apart, each a line across the front with two short legs back, the front wheels just behind the line;
  - no sudden moves: cars steer across the road at a believable rate, a car closing in from behind starts to pull out before it reaches the gearbox ahead, the field runs two by two only until it has funnelled through Turn 1, and a queue of cars at a hairpin stays in line instead of being shoved apart;
  - a safety car with flashing lights that joins ahead of the leader, gathers the field behind it and pulls in before the restart.
- Watch any race moment: click an entry in the race log, an overtake marker on the map (⇄ with the number of passes at that corner) or a dot on the lap chart. The replay jumps to just before it and plays it on the TV cameras.
- Watch highlights: a reel of the start, the crashes, spins and contact, the safety-car restarts, the best passes and the finish, played back to back with captions. Next moment skips ahead.
  - The passes are picked like a broadcaster would: for the lead and the podium first, then late in the race, then real passes over easy DRS ones, never the same two cars twice and not the start shuffle.
  - Each pass is shot from behind the attacker as it closes in, then cut to the trackside camera that looks at the place it happens, as long as nothing (a building, a tree) is in the way. Crashes and spins stay on the chase camera so you always see the car.
- The race HUD shows your position, the lap, the gap to the cars ahead and behind, and the tyre compound and its age. A banner shows the safety car, VSC and pit lane.
- The engine cracks on upshifts and pops on downshifts. Tyres squeal at the grip limit, and the crowd gets louder past the grandstands.
- A HUD with shift lights, speed, gear, lateral G, throttle and brake, DRS, lap time, the street you're on and the distance to the next turn, plus a mini-map.
- An eight-speed gearbox spaced around how hard the car pulls: out of a slow corner it snaps through 3rd, 4th and 5th about every 0.6–0.8 s, with longer steps higher up as the pull fades, and 8th from about 290 km/h. Every upshift comes at 11,950 rpm, just as the shift lights fill and flash blue. On the way into a corner it drops a gear as soon as that gear lands at 11,400 rpm, so the revs stay up through the corner.
- Keys: Space plays or pauses, C cycles cameras (Shift+C goes back), M turns sound on or off, Esc closes.

### Track match
- Compares your circuit with the 2026 calendar venues on average speed, corner density, longest straight, length and street character.
- Ranks which cars and drivers should suit it. This uses 2026 standings plus poles, wins and fastest laps at the closest matching circuits.

### On a phone
- A compact header: the search box, then one swipeable row with Draw area, Use this view, Real F1 circuits and the city list.
- A bar along the bottom jumps between the map, Circuit, Race and Track match, and starts the onboard lap. The tabs stay pinned at the top as you scroll.
- The race replay has a Play button on the map itself, and starting it from the panel scrolls the map into view.
- The onboard view fills the screen. The main controls are close, pause and camera; More shows whose car, speed, time of day and sound. Held sideways, the controls fit on one row and the HUD moves to the corner.

## Data and limits
- three.js loads from cdnjs only when you open the onboard view.
- Place search uses OpenStreetMap's Nominatim, with Photon (komoot) as a fallback.
- Elevation comes from the AWS Terrain Tiles open dataset (Mapzen terrarium tiles), about 30 m resolution in most places. It's smoothed along the track, so very short ramps and bridges don't show.
- Street data © OpenStreetMap contributors (ODbL). Map tiles © Esri.
- Real circuit outlines come from [bacinger/f1-circuits](https://github.com/bacinger/f1-circuits), MIT licence, Copyright (c) 2019-2025 Tomislav Bacinger. Start lines, pit sides and pit lane entries and exits were taken from OpenStreetMap raceway data (© OpenStreetMap contributors, ODbL). The model gives each circuit one typical width, so it is not surveyed corner by corner.
- 2026 results and standings come from published sources, current to the Qatar GP: the 2026 season page on Wikipedia, formula1.com and RaceFans. Circuit figures are approximate public numbers.
- Teams don't publish car telemetry, so "which car suits the track" is inferred from results, not measured.
- The racing line is worked out inside the real road width, so tight junctions are slow corners as they would be on a real street circuit.
- Lap times, widths and race outcomes come from a simplified model. They're a fun estimate, not an FIA homologation.
- The free Overpass servers can be busy. The app retries, switches between several servers, and remembers areas you've already loaded.
