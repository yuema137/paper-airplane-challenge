"""Draft input replay. Acceptance here earns no flight score."""
import argparse, copy, hashlib, json, math, sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
PAPER=ROOT.parent
sys.path.insert(0,str(PAPER/'fold-sequence'))
sys.path.insert(0,str(PAPER))
from replay_dart import clip, rotate, check_state, frame, compare_final, digest, serialize, area, TOL
from launch_rules import validate_launch,parse_launch_json_float
from validate_material import check as check_material
from fold_collisions import check_no_transverse_intersections


def vector(value,n):
    if not isinstance(value,list) or len(value)!=n or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>10 for v in value):
        raise ValueError('finite bounded numeric vector required')
    return np.array(value,float)


def material_points(value,n):
    # NumPy treats False as 0.0. Reject JSON booleans before that coercion so
    # the runtime verifier enforces the public schema's numeric coordinates.
    if (not isinstance(value,list) or not 3<=len(value)<=10000 or
        any(not isinstance(point,list) or len(point)!=n or
            any(type(v) not in (int,float) or not math.isfinite(v) for v in point)
            for point in value)):
        raise ValueError('final material coordinates must be finite numeric arrays')


def region_prefixes(op,pieces):
    """Optional original-material region ancestry filter, before spatial clipping."""
    if 'material_region_prefixes' not in op:return None
    prefixes=op['material_region_prefixes']
    if (not isinstance(prefixes,list) or not 1<=len(prefixes)<=256 or
        any(not isinstance(q,str) or not q or len(q)>6000 or '\x00' in q or
            any(not part for part in q.split('/')) for q in prefixes)):
        raise ValueError('material_region_prefixes must be a nonempty bounded list of complete region paths')
    if len(set(prefixes))!=len(prefixes):raise ValueError('duplicate material region prefix')
    if any(not any(p['id']==q or p['id'].startswith(q+'/') for p in pieces) for q in prefixes):
        raise ValueError('material region prefix does not match any current region')
    return prefixes


def selected_material_region(piece,half,prefixes):
    return (half==0 or piece['half']==half) and (prefixes is None or
        any(piece['id']==q or piece['id'].startswith(q+'/') for q in prefixes))


def check_hinge_axis_attachment(pieces,selected,origin,axis):
    """A material junction shared by moving/fixed regions must stay fixed.

    Check the pre-rotation material vertex-on-edge incidences used by check_state.
    Endpoint agreement after360 degrees cannot establish this condition.
    """
    selected=set(selected)
    uv=np.vstack([p['uv']for p in pieces]);xyz=np.vstack([p['xyz']for p in pieces])
    moving=np.array([p['id']in selected for p in pieces for _ in p['uv']],dtype=bool)
    unit=axis/np.linalg.norm(axis);maximum=0.;incidences=0
    for p in pieces:
        opposite=moving!=(p['id']in selected)
        if not np.any(opposite):continue
        u,x=p['uv'],p['xyz']
        for i in range(len(u)):
            j=(i+1)%len(u);edge=u[j]-u[i];squared=edge@edge
            if squared<=0:raise ValueError('degenerate material edge')
            ts=(uv-u[i])@edge/squared
            distance=np.linalg.norm(uv-(u[i]+ts[:,None]*edge),axis=1)
            hits=np.flatnonzero(opposite&(ts>=-1e-10)&(ts<=1+1e-10)&(distance<1e-11))
            if not len(hits):continue
            # Include both sides of the existing junction, which can differ by
            # the same small world-space tolerance allowed by check_state.
            points=np.vstack([xyz[hits],x[i]+ts[hits,None]*(x[j]-x[i])])
            error=float(np.max(np.linalg.norm(np.cross(points-origin,unit),axis=1)))
            maximum=max(maximum,error);incidences+=len(hits)
    if maximum>TOL:raise ValueError('moving/stationary material junction is off hinge axis')
    return {'max_hinge_junction_axis_distance_m':maximum,'moving_fixed_material_incidences':incidences}


def replay(operations, *, on_frame=None, on_motion=None):
    if not isinstance(operations,list) or not 1<=len(operations)<=64:
        raise ValueError('prototype operation budget 1..64')
    pieces=[]
    for half in [1,-1]:
        u=np.array([[0.,0.],[.297,0.],[.297,half*.105],[0.,half*.105]])
        if half<0:u=u[::-1]
        pieces.append({'id':'sheet/right' if half==1 else 'sheet/left','half':half,'uv':u,'xyz':np.column_stack([u,np.zeros(4)])})
    ids=set();reports=[];remaining_area=.210*.297;has_trim=False
    for op in operations:
        allowed={'id','kind','selected_material_half','selection_rule','selection_plane','resolved_region_ids','axis_world_origin_m','axis_world_direction','delta_angle_deg','translation_m','material_region_prefixes','normal','offset_m'}
        if not isinstance(op,dict) or set(op)-allowed:raise ValueError('unknown operation fields')
        name=op['id']
        if not isinstance(name,str) or not name or len(name)>80 or name in ids:raise ValueError('unique short operation id required')
        ids.add(name)
        if op.get('kind')=='trim':
            if set(op)!={'id','kind','normal','offset_m'}:raise ValueError('trim fields mismatch; cutting applies to every layer')
            normal=vector(op['normal'],3);offset=op['offset_m']
            if abs(np.linalg.norm(normal)-1)>1e-8:raise ValueError('unit trim normal required')
            if type(offset) not in (int,float) or not math.isfinite(offset):raise ValueError('finite trim offset required')
            ready=[];motion_before=[];motion_moving=[]
            for p in pieces:
                child=clip(p,normal,offset,False)
                if child is not None:
                    child['id']=p['id']+'/'+name+'~keep';ready.append(child)
                    if on_motion is not None:motion_before.append(copy.deepcopy(child))
                if on_motion is not None and np.max(p['xyz']@normal-offset)>1e-13:
                    discarded=clip(p,normal,offset,True)
                    if discarded is not None:
                        discarded['id']=p['id']+'/'+name+'~discard'
                        motion_before.append(discarded);motion_moving.append(discarded)
            if not ready:raise ValueError('trim removed all material')
            if len(ready)>256:raise ValueError('prototype material-region budget')
            after=sum(area(p['uv']) for p in ready)
            if after>remaining_area+1e-12:raise ValueError('trim increased material area')
            checks=check_state(ready,after,require_edge_connected=True)
            pieces=ready;remaining_area=after;has_trim=True
            reports.append({'id':name,'material_regions':len(pieces),**checks,'state_sha256':digest(serialize(pieces))})
            if on_frame is not None:on_frame(frame(pieces,'step'))
            if on_motion is not None:on_motion({'operation':copy.deepcopy(op),'before':copy.deepcopy(motion_before),'moving':copy.deepcopy(motion_moving),'after':copy.deepcopy(pieces)})
            continue
        origin=vector(op['axis_world_origin_m'],3);axis=vector(op['axis_world_direction'],3)
        if abs(np.linalg.norm(axis)-1)>1e-8:raise ValueError('unit hinge axis required')
        angle=op['delta_angle_deg']
        if type(angle) not in (int,float) or not math.isfinite(angle) or abs(angle)>360:raise ValueError('finite bounded fold angle required')
        if op['kind']=='whole_sheet_rigid_pose':
            if set(op)!= {'id','kind','resolved_region_ids','axis_world_origin_m','axis_world_direction','delta_angle_deg','translation_m'}:raise ValueError('whole pose fields mismatch')
            ready=pieces;selected=[p['id'] for p in pieces]
        elif op['kind']=='hinge_rotate':
            if 'translation_m' in op:raise ValueError('hinge cannot translate')
            if 'normal' in op or 'offset_m' in op:raise ValueError('trim fields cannot be added to a hinge')
            half=op['selected_material_half']
            if type(half) is not int or half not in [-1,0,1]:raise ValueError('selected half must be -1, 0 (both original halves), or 1')
            prefixes=region_prefixes(op,pieces)
            plane=op['selection_plane'];rule=op['selection_rule']
            if rule not in ['all_regions_of_half','all_current_positive_halfspace_layers_of_half']:raise ValueError('unsupported layer selection rule')
            if (plane is None)!=(rule=='all_regions_of_half'):raise ValueError('selection rule and plane disagree')
            if plane is not None:
                if set(plane)!={'normal','offset_m'}:raise ValueError('selection plane fields')
                n=vector(plane['normal'],3);off=plane['offset_m']
                if np.linalg.norm(n)<1e-8 or type(off) not in (int,float) or not math.isfinite(off) or abs(off)>1:raise ValueError('invalid plane')
            ready=[];selected=[]
            for p in pieces:
                if not selected_material_region(p,half,prefixes):ready.append(p);continue
                if plane is None:ready.append(p);selected.append(p['id']);continue
                for moving in [False,True]:
                    child=clip(p,n,off,moving)
                    if child is None:continue
                    child['id']=p['id']+'/'+name+('~move' if moving else '~stay')
                    ready.append(child)
                    if moving:selected.append(child['id'])
        else:raise ValueError('unsupported operation kind')
        if len(ready)>256:raise ValueError('prototype material-region budget')
        if op['resolved_region_ids']!=selected:raise ValueError('selected layers differ from recomputed selection')
        if not selected:raise ValueError('empty operation')
        attachment=check_hinge_axis_attachment(ready,selected,origin,axis)if op['kind']=='hinge_rotate'else{}
        if on_motion is not None:
            motion_before=copy.deepcopy(ready)
            motion_moving=copy.deepcopy([p for p in ready if p['id'] in selected])
        for p in ready:
            if p['id'] in selected:p['xyz']=rotate(p['xyz'],origin,axis,angle)
            if op['kind']=='whole_sheet_rigid_pose':p['xyz']+=vector(op['translation_m'],3)
        pieces=ready
        reports.append({'id':name,'material_regions':len(pieces),**attachment,**check_state(pieces,remaining_area,require_edge_connected=has_trim),'state_sha256':digest(serialize(pieces))})
        if on_frame is not None:on_frame(frame(pieces,"step"))
        if on_motion is not None:on_motion({'operation':copy.deepcopy(op),'before':motion_before,'moving':motion_moving,'after':copy.deepcopy(pieces)})
    return pieces,reports


def verify(doc):
    if not isinstance(doc,dict) or set(doc)!={'schema','name','launch','operations','final_material_map'}:raise ValueError('submission fields mismatch; no submitted score or material overrides')
    if doc['schema']!='openphysics:paper-submission-v0':raise ValueError('unsupported schema')
    if not isinstance(doc['name'],str) or len(doc['name'])>100:raise ValueError('short design name required')
    launch=validate_launch(doc['launch'])
    pieces,reports=replay(doc['operations'])
    surface_check=check_no_transverse_intersections(pieces,tolerance=TOL)
    final=doc['final_material_map']
    if set(final)!={'material_uv_m','spatial_xyz_m','triangles'}:raise ValueError('final material map fields mismatch')
    material_points(final['material_uv_m'],2)
    material_points(final['spatial_xyz_m'],3)
    target={'frame_unit':'m','vertices_coords':final['material_uv_m'],'faces_vertices':final['triangles'],
            'file_frames':[{'frame_parent':0,'frame_inherit':True,'vertices_coords':final['spatial_xyz_m']}],'op:launch':doc['launch']}
    retained=None
    if any(op['kind']=='trim' for op in doc['operations']):
        # This footprint is derived by replay; submissions cannot override it.
        retained=[np.column_stack([.105-p['uv'][:,1],p['uv'][:,0]]).tolist() for p in pieces]
    checked=check_material(target,retained_material=retained)
    match=compare_final(pieces,target)
    canonical=frame(pieces,'evaluator replay output')
    return {'status':'input-replay-verified','flight_score':None,'name':doc['name'],'launch':launch,'operations':reports,'final_material_match':match,'final_surface_check':surface_check,'properties':checked['properties'],
            'evaluator_geometry':{'material_uv_m':canonical['op:material_uv_m'],'spatial_xyz_m':canonical['vertices_coords'],'triangles':canonical['faces_vertices']},
            'pending':['continuous folding collisions and thickness/layer order','general aerodynamic geometry adapter and data calibration','flight integration and score']}


def read(path):
    with path.open('rb') as stream:raw=stream.read(4_000_001)
    if len(raw)>4_000_000:raise ValueError('prototype input byte budget')
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError('duplicate JSON key')
            result[k]=v
        return result
    def integer(s):
        if len(s)>16:raise ValueError('JSON integer budget')
        return int(s)
    def floating(s):
        if len(s)>40:raise ValueError('JSON float budget')
        v=parse_launch_json_float(s)
        if not math.isfinite(v):raise ValueError('finite JSON number required')
        return v
    text=raw.decode('utf-8');depth=0;quoted=False;escape=False
    for c in text:
        if quoted:
            if escape:escape=False
            elif c=='\\':escape=True
            elif c=='"':quoted=False
        elif c=='"':quoted=True
        elif c in '[{':
            depth+=1
            if depth>16:raise ValueError('JSON nesting budget')
        elif c in ']}':depth-=1
    doc=json.loads(text,object_pairs_hook=pairs,parse_int=integer,parse_float=floating,parse_constant=lambda s: (_ for _ in ()).throw(ValueError('invalid numeric constant')))
    # Keep the original decimal only for the speed bound. Geometry validators
    # deliberately require ordinary JSON number types and continue rejecting bool.
    def ordinary_numbers(value,path=()):
        if isinstance(value,dict):return {k:ordinary_numbers(v,path+(k,)) for k,v in value.items()}
        if isinstance(value,list):return [ordinary_numbers(v,path+(i,)) for i,v in enumerate(value)]
        if isinstance(value,float) and path[:2]==('launch','angular_velocity_body_rad_s'):
            if getattr(value,'exact_decimal',value)!=0:raise ValueError('initial angular velocity is fixed at exact zero')
        if isinstance(value,float) and path!=('launch','speed_m_s'):return float(value)
        return value
    doc=ordinary_numbers(doc)
    return doc,hashlib.sha256(raw).hexdigest()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('submission',type=Path);parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    try:
        doc,sha=read(a.submission);receipt=verify(doc);receipt['submission_sha256']=sha
        receipt['checker_sources_sha256']={str(p.relative_to(PAPER.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(__file__).with_name('fold_collisions.py'),PAPER/'fold-sequence/replay_dart.py',PAPER/'validate_material.py',PAPER/'launch_rules.py',PAPER.parent/'paper_mass_controls.py']}
    except (ValueError,KeyError,TypeError,IndexError,OverflowError) as e:
        receipt={'status':'invalid-input','reason':str(e),'flight_score':None}
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in receipt.items() if k in ['status','flight_score','reason']},ensure_ascii=False))
