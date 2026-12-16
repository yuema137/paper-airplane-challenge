#!/usr/bin/env python3
"""Prepare submissions with the existing fold replay/checker; no flight solver."""
import sys
sys.dont_write_bytecode=True
import argparse,copy,hashlib,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PAPER=ROOT.parent
sys.path[:0]=[str(PAPER/'submission'),str(PAPER)]
import verify_submission as checker
from launch_rules import body_orientation,validate_launch,parse_speed_argument
PRESETS={'dart':ROOT/'presets/dart.recipe.json','wide-dart':ROOT/'presets/wide-dart.recipe.json'}

def number(value):
 v=float(value)
 if not math.isfinite(v):raise argparse.ArgumentTypeError('A finite numeric value is required')
 return v

def load_recipe(path):
 # Reuse the existing bounded/strict JSON reader, including duplicate-key rejection.
 recipe,_=checker.read(Path(path))
 if not isinstance(recipe,dict)or set(recipe)!={'format','name','unit','steps'}:raise ValueError('Recipe fields must be format, name, unit and steps')
 if recipe['format']!='paper-authoring-v0'or recipe['unit']!='mm':raise ValueError('Recipe format must be paper-authoring-v0 and length unit must be mm')
 if not isinstance(recipe['steps'],list)or not 1<=len(recipe['steps'])<=64:raise ValueError('The recipe must contain 1 to 64 steps')
 return recipe

def finite_vector(v,n,label):
 if not isinstance(v,list)or len(v)!=n or any(type(x)not in(int,float)or not math.isfinite(x)for x in v):raise ValueError(label+' must be an array of finite numbers')
 return v

def operation(step):
 common={'id','label','action','axis_point_mm','axis_direction','angle_deg'}
 if not isinstance(step,dict):raise ValueError('Each step must be an object')
 action=step.get('action')
 if action=='trim':
  if set(step)!={'id','label','action','normal','offset_mm'}:raise ValueError('A trim step requires id, label, action, normal and offset_mm')
  if not isinstance(step['label'],str):raise ValueError('label must be a string')
  n=finite_vector(step['normal'],3,'trim-plane unit normal')
  if abs(math.sqrt(sum(v*v for v in n))-1)>1e-8:raise ValueError('The trim-plane normal must be a unit vector')
  off=step['offset_mm']
  if type(off)not in(int,float)or not math.isfinite(off):raise ValueError('offset_mm must be a finite number')
  return {'id':step['id'],'kind':'trim','normal':list(n),'offset_m':off/1000}
 extra={'material_half','select_positive'}if action=='fold'else{'translation_mm'}if action=='pose'else set()
 if action not in ['fold','pose']or set(step)-({'material_region_prefixes'}if action=='fold'else set())!=common|extra:raise ValueError('Invalid step fields; action must be fold, pose or trim. Use an exported template.')
 if not isinstance(step['label'],str):raise ValueError('label must be a string')
 point=finite_vector(step['axis_point_mm'],3,'hinge origin');axis=finite_vector(step['axis_direction'],3,'hinge direction')
 op={'id':step['id'],'kind':'hinge_rotate'if action=='fold'else'whole_sheet_rigid_pose','axis_world_origin_m':[x/1000 for x in point],'axis_world_direction':list(axis),'delta_angle_deg':step['angle_deg'],'resolved_region_ids':[]}
 if action=='pose':op['translation_m']=[x/1000 for x in finite_vector(step['translation_mm'],3,'whole-sheet translation')]
 else:
  half=step['material_half'];selection=step['select_positive']
  if type(half)is not int or half not in [-1,0,1]:raise ValueError('material_half must be -1, 0 or +1; 0 selects both original paper halves together')
  if 'material_region_prefixes' in step:op['material_region_prefixes']=copy.deepcopy(step['material_region_prefixes'])
  op.update(selected_material_half=half,selection_rule='all_regions_of_half'if selection is None else'all_current_positive_halfspace_layers_of_half',selection_plane=None)
  if selection is not None:
   if not isinstance(selection,dict)or set(selection)!={'normal','offset_mm'}:raise ValueError('select_positive must be null or contain normal and offset_mm')
   n=finite_vector(selection['normal'],3,'selection-plane normal');off=selection['offset_mm']
   if type(off)not in(int,float)or not math.isfinite(off):raise ValueError('offset_mm must be a finite number')
   op['selection_plane']={'normal':n,'offset_m':off/1000}
 return op

def resolved_ids(pieces,op):
 if op['kind']=='whole_sheet_rigid_pose':return[p['id']for p in pieces]
 selected=[];prefixes=checker.region_prefixes(op,pieces)
 for p in pieces:
  if not checker.selected_material_region(p,op['selected_material_half'],prefixes):continue
  plane=op['selection_plane']
  if plane is None:selected.append(p['id'])
  elif checker.clip(p,checker.np.array(plane['normal']),plane['offset_m'],True)is not None:selected.append(p['id']+'/'+op['id']+'~move')
 return selected

def make_submission(recipe,launch,name=None):
 validate_launch(launch)
 # Obtain the evaluator's initial full sheet with a discarded identity pose.
 initial={'id':'authoring-initial-state','kind':'whole_sheet_rigid_pose','axis_world_origin_m':[0,0,0],'axis_world_direction':[1,0,0],'delta_angle_deg':0,'translation_m':[0,0,0],'resolved_region_ids':['sheet/right','sheet/left']}
 pieces,_=checker.replay([initial]);ops=[]
 for i,step in enumerate(recipe['steps'],1):
  try:
   op=operation(step)
   if op['kind']!='trim':op['resolved_region_ids']=resolved_ids(pieces,op)
   # The original verifier performs the rotation, partition and continuity checks.
   pieces,_=checker.replay(ops+[op]);ops.append(op)
  except (ValueError,KeyError,TypeError,IndexError)as e:raise ValueError(f"Step {i} {step.get('id','?') if isinstance(step,dict) else '?'}: {e}")from e
 final=checker.frame(pieces,'authoring output')
 # Reuse the existing material mesh packager to join duplicate vertices and T-junctions.
 from reference_designs import conform
 uv=checker.np.asarray(final['op:material_uv_m']);internal=checker.np.column_stack([uv[:,1],.105-uv[:,0]])
 # Preserve old output bytes. A small material edge can lose significant digits
 # during export. Retry only that failure, without relaxing any verification.
 for digits in (13,14,15):
  packed=conform(internal,final['vertices_coords'],final['faces_vertices'],'authoring material map',digits=digits)
  doc={'schema':'openphysics:paper-submission-v0','name':name or recipe['name'],'launch':launch,'operations':ops,'final_material_map':{'material_uv_m':packed['vertices_coords'],'spatial_xyz_m':packed['file_frames'][0]['vertices_coords'],'triangles':packed['faces_vertices']}}
  try:
   return doc,checker.verify(doc)
  except ValueError as exc:
   if digits==15 or str(exc) not in ("folded material was stretched","material faces must have positive orientation"):raise

def atomic_json(path,doc):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.tmp');tmp.write_text(json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False)+'\n');tmp.replace(path)

def launch_from_args(a):
 if a.quaternion is not None:
  if any(v is not None for v in [a.pitch,a.yaw,a.roll]):raise ValueError('--quaternion cannot be combined with --pitch, --yaw or --roll')
  q=a.quaternion
 else:q=body_orientation(nose_up_deg=4 if a.pitch is None else a.pitch,heading_deg=0 if a.yaw is None else a.yaw,roll_deg=0 if a.roll is None else a.roll)
 launch={'speed_m_s':a.speed,'elevation_deg':a.elevation,'attitude_quaternion_wxyz':q,'angular_velocity_body_rad_s':[0,0,0]}
 validate_launch(launch);return launch

def main(argv=None):
 p=argparse.ArgumentParser(description='Build replayable JSON from a stepwise recipe in millimetres and an independent release; no score is calculated.')
 sub=p.add_subparsers(dest='command',required=True)
 sub.add_parser('list',help='List the two available folding presets')
 t=sub.add_parser('template',help='Export editable folding steps');t.add_argument('--preset',choices=PRESETS,default='dart');t.add_argument('--output','-o',type=Path,required=True)
 b=sub.add_parser('build',help='Build and verify with verify_submission');source=b.add_mutually_exclusive_group(required=True);source.add_argument('--preset',choices=PRESETS);source.add_argument('--recipe',type=Path)
 b.add_argument('--name');b.add_argument('--speed',type=parse_speed_argument,default=5,help='Initial centre-of-mass speed in m/s, 0 < v <= 40; default 5');b.add_argument('--elevation',type=number,default=0,help='Velocity elevation in [-90, 90] degrees, independent of nose orientation')
 b.add_argument('--pitch',type=number,help='Nose-up attitude in degrees; default 4, independent of velocity elevation');b.add_argument('--yaw',type=number,help='Body yaw in degrees; default 0');b.add_argument('--roll',type=number,help='Body roll in degrees; default 0');b.add_argument('--quaternion',type=number,nargs=4,metavar=('W','X','Y','Z'),help='Unit quaternion wxyz, body to world; mutually exclusive with the three attitude angles')
 b.add_argument('--output','-o',type=Path,required=True);b.add_argument('--receipt',type=Path,help='Optional input-verification receipt without a flight score')
 a=p.parse_args(argv)
 try:
  if a.command=='list':
   for key,path in PRESETS.items():r=load_recipe(path);print(f"{key}: {r['name']}, {len(r['steps'])}")
   return 0
  if a.command=='template':atomic_json(a.output,load_recipe(PRESETS[a.preset]));print('Editable recipe exported: '+str(a.output));return 0
  recipe_path=a.recipe or PRESETS[a.preset];recipe=load_recipe(recipe_path);doc,receipt=make_submission(recipe,launch_from_args(a),a.name)
  raw=json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
  if len(raw.encode())>4_000_000:raise ValueError('Generated file exceeds the verifier input budget of 4 MB')
  atomic_json(a.output,doc)
  # Round-trip the actual emitted JSON through the original bounded reader/checker.
  saved,sha=checker.read(a.output);receipt=checker.verify(saved);receipt['submission_sha256']=sha;receipt['authoring_recipe_sha256']=hashlib.sha256(recipe_path.read_bytes()).hexdigest()
  if a.receipt:atomic_json(a.receipt,receipt)
  print(json.dumps({'status':receipt['status'],'output':str(a.output),'steps':len(doc['operations']),'mass_g':receipt['properties']['mass_kg']*1000,'launch':doc['launch'],'flight_score':None},ensure_ascii=False));return 0
 except (ValueError,KeyError,TypeError,IndexError,OSError)as e:p.exit(2,'Build failed: '+str(e)+'\n')
if __name__=='__main__':sys.exit(main())
