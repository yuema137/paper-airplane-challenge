"""Community bonus. Only process locally replayed v0.1 evidence."""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from big_loop import measure

KIT = Path(__file__).resolve().parents[1] / 'kit'
sys.path[:0] = [str(KIT), str(KIT / 'runtime/baseline/check_data/paper-a4')]
import check_trials
import stunt_events as events


def score(folder):
    audit = check_trials.check(folder / 'source.json', folder / 'trials')
    trials = []
    for index in range(1, 6):
        path = folder / 'trials' / str(index) / 'flight' / 'trajectory.csv'
        with path.open() as handle:
            states = [[float(row[k]) for k in ('t_s','x_e','y_e','z_e','qx','qy','qz','qw')]
                      for row in csv.DictReader(handle)]
        windows = []
        for samples, axis in events.path_chunks(states, events.derivatives(states), True):
            windows.extend((a,b) for a,b in events.turns(samples)
                           if events.loop_geometry(states,a,b,axis))
        z = np.asarray(states)
        closures = measure(z[:,0],z[:,1:4],windows)
        for loop in closures:
            del loop['xy']
            loop['duration_s'] = loop['end'] - loop['start']
        turns = [dict(start=a,end=b,duration_s=b-a) for a,b in windows]
        trials.append(dict(trial=index,turns=turns,closures=closures,
                           count=sum(loop['big'] for loop in closures)))
    best = max(t['count'] for t in trials)
    return dict(rule='big-loop-v1', award='Big Loop', awarded=best>0,
                source_sha256=audit['source_sha256'], trials=trials,
                hits=sum(t['count']>0 for t in trials), best_single_throw=best)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path,help='Completed local v0.1 output directory')
    print(json.dumps(score(cli.parse_args().folder),indent=2,allow_nan=False))
