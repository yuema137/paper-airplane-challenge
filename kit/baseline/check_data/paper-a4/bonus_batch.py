"""Exploratory joint replay. Only evaluator-generated trajectories enter the book."""
import argparse, json, math
from pathlib import Path
import assess_design, bonus_intake, bonus_verifier, triplicate

def best_of(flights):
    best = {}
    binding = None
    for launch_id, receipt in flights:
        if receipt['status'] != 'recomputed-exploratory-achievements':
            continue
        current = (receipt['evaluator_geometry_sha256'], receipt['source_sha256'], receipt['protocol_id'])
        if binding is not None and current != binding:
            raise ValueError('cannot pool different geometries or challenge versions')
        binding = current
        for project in receipt['projects']:
            if project['status'] != 'observed':
                continue
            kind, events = project['kind'], project['events']
            value = math.fsum(e['value'] for e in events)
            lower = kind in ('Soft landing','Straight flight','Target landing')
            if kind not in best or (value < best[kind]['value'] if lower else value > best[kind]['value']):
                best[kind] = dict(launch_id=launch_id, value=value, unit=events[0]['unit'])
    return best

def run(path, output, extra=None, timeout_s=1500):
    design, _ = triplicate.load_design(path)
    launches = [] if extra is None else bonus_intake.read_launches(extra)
    if not isinstance(launches, list):
        raise ValueError('additional launches must be a list')
    plan = bonus_intake.prepare(design, [design['launch'], *launches])
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    triplicate.write(output/'plan.json',plan)
    source = output/'design.json'
    triplicate.write(source,design)
    main, code = assess_design.assess_design(source,output/'main',timeout_s=timeout_s)
    summary = dict(official_score=False, main_status=main['status'], status='incomplete',
                   budget=plan['budget'], design_id=plan['design_identity']['design_id'],
                   main_mean_m=main['exploratory_mean_distance_m'], flights=[], best={})
    def finish(code):
        triplicate.write(output/'summary.json',summary)
        return summary, code
    if code:
        return finish(code)
    flights = []
    for i, item in enumerate(plan['trials']):
        if i == 0:
            zero = output/'main/triplicate/zero'
            submitted = zero/'submitted-design.json'
            actual, _ = triplicate.load_design(submitted)
            if actual != triplicate.perturb_attitude(design,0):
                raise ValueError('central trial differs from the prescribed launch')
            receipt = bonus_verifier.evaluate_run(zero/'flight',submitted)
        else:
            submitted = output/f'extra-{i}.json'
            triplicate.write(submitted,item['submission'])
            receipt, _ = bonus_verifier.run_design(submitted,output/f'extra-{i}',timeout_s=timeout_s)
        triplicate.write(output/f'achievement-{i}.json',receipt)
        flights.append((item['launch_id'],receipt))
        summary['flights'].append(dict(launch_id=item['launch_id'],reuse_main_zero=i==0,
                                       launch=item['launch'],status=receipt['status']))
    if any(r['status']!='recomputed-exploratory-achievements' for _,r in flights):
        return finish(4)
    qualified = [(key,dict(r,projects=[p for p in r['projects'] if p['target_met'] and not p['pilot']])) for key,r in flights]
    summary.update(status='completed-exploratory-replay',best=best_of(flights),challenge_badges=best_of(qualified))
    return finish(0)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('design',type=Path)
    p.add_argument('--extra',type=Path,help='JSON array of additional launch objects')
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    try:
        report,code=run(args.design,args.output,args.extra)
    except (ValueError,KeyError,TypeError,OverflowError,IndexError,OSError,RuntimeError) as error:
        p.exit(4,'No bonus assessment: '+str(error)+'\n')
    print(json.dumps(report,ensure_ascii=False))
    raise SystemExit(code)
