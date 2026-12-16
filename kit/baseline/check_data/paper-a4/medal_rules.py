"""Single-flight exploratory targets, shared by the evaluator and the gallery."""
from math import isfinite

# A route is experimental until it has a defensible physical check.
RULES = {
'Distance': ('Flight performance','Fly at least 10 m.','Measure 10 m on the ground and mark the first contact point.'),
'Hang time': ('Flight performance','Remain airborne for at least 5 s from release to first ground contact.','Film from the side indoors without wind; identify release and first contact frame by frame.'),
'Gentle throw': ('Flight performance','Release at no more than 5 m/s and fly at least 3 m.','Place two marks 1 m apart along the throw and use slow motion to estimate release speed.'),
'Reach the sky': ('Flight performance','Reach a centre-of-mass height of at least 5 m above ground.','Film from the side against a wall with height marks; check overhead clearance first.'),
'Soft landing': ('Flight performance','Fly at least 5 m with a pre-contact speed no greater than 3 m/s.','Place a ruler near landing and review the last frames; the simulation estimates speed from the final two three-dimensional positions.'),
'Low flight': ('Flight performance','Fly at least 1 m continuously with centre height between 0.20 and 0.50 m above ground.','Mark a 1 m runway with height references at both ends and film from the side.'),
'Straight flight': ('Flight performance','Advance at least 10 m while staying within 0.10 m of the centreline.','Mark a 20 cm wide straight lane and film from above; also test release perturbations for symmetric aircraft.'),
'Target landing': ('Field challenges','Land with the centre-of-mass ground projection within a circle of diameter 1 m centred 10 m ahead, at first contact.','Mark a circular target and the aircraft balance point; film obliquely from above and inspect the first contact frame.'),
'Clear the fence and land': ('Field challenges','Clear a fence 5 m ahead and 1 m high, then land between 7 and 12 m ahead.','Use paper tape for a 2 m wide fence; the whole aircraft must pass between its sides and above the tape, and the landing centre projection must stay in the lane.'),
'Single hoop': ('Hoops and returns','Pass the entire aircraft through a hoop 5 m ahead, centred 1.5 m high with inner diameter 0.70 m.','Suspend a light hoop and film from the side to check wingtip clearance.'),
'Thread three hoops': ('Hoops and returns','Pass through the hoops at 2, 3.5 and 5 m in that order.','The hoop centres are 1.7, 1.7 and 1.5 m high; inner diameters are 1.1, 1.0 and 0.9 m.'),
'Boomerang': ('Hoops and returns','First travel at least 3 m horizontally, then return in flight within 0.30 m of the release point in three dimensions; landing near the thrower does not count.','Step aside after release; use side and front video to check return position and height.'),
'Full roll': ('Aerobatic sequences','Complete one full roll about the aircraft longitudinal axis.','Mark the two wingtips in different colours and count complete rolls in slow-motion rear video.'),
'Horizontal orbit': ('Aerobatic sequences','Complete a full horizontal orbit of the flight path in top view.','Film the entire flight from above; nose rotation alone or vertical loops do not count.'),
'Vertical loop': ('Aerobatic sequences','Complete a full vertical loop of the flight path in side view.','Film the flight path from the side; attitude flips without a loop in the path do not count.'),
'Inverted flight': ('Aerobatic sequences','Remain continuously inverted for at least 0.5 s in one interval; then compare the total inverted time of that flight.','Mark the aircraft upper surface and review in slow motion; brief inversion during a roll can be misleading.'),
'Single arch': ('Skywriting','Advance at least 5 m with exactly one arch whose maximum height is between 2.25 and 2.75 m above ground.','Mark two height lines in the background and film from the side to check the maximum height.'),
'Wave': ('Skywriting','Trace at least two consecutive visible peaks in side view.','Use a fixed side camera; each excursion must rise and fall at least 15 cm and advance at least 0.5 m, with backward travel at most 5% of net advance.'),
'S-shaped flight': ('Skywriting','Turn at least 45 degrees to one side, then at least 45 degrees in the opposite direction.','From overhead footage, connect event start and end; the chord must be at least 1 m, and each lobe must deviate at least 20 cm and 8% of chord length on opposite sides.'),
}
PILOT={'Wave','Soft landing','Low flight','Straight flight','Boomerang','Inverted flight','Horizontal orbit','Full roll','S-shaped flight'}
def qualifies(kind, events):
    if not events or kind not in RULES:return False
    values=[e['value'] for e in events]
    if not all(isfinite(v) and v>=0 for v in values):return False
    v=max(values)
    return {'Distance':v>=10,'Hang time':v>=5,'Gentle throw':v>=3,'Reach the sky':v>=5,
            'Soft landing':v<=3,'Low flight':v>=1,'Straight flight':v<=.1,'Inverted flight':v>=.5}.get(kind,True)
