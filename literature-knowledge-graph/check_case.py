#!/usr/bin/env python3
"""Check case ID, common contract field lists, and simple JSON Schema types."""
import argparse
import json
from pathlib import Path


def fields(contract):
    if isinstance(contract,list):
        names=set()
        for item in contract:
            if isinstance(item,str):
                names.add(item)
            elif isinstance(item,dict) and isinstance(item.get('name') or item.get('field'),str):
                names.add(item.get('name') or item.get('field'))
            else: return None
        return names
    if isinstance(contract,dict):
        for key in ('required','required_fields','fields'):
            if key in contract: return fields(contract[key])
        if isinstance(contract.get('properties'),dict): return set()
        if contract and all(isinstance(k,str) for k in contract) and not set(contract) & {'type','description','schema','format','example','artifacts'}:
            return set(contract)
    return None


TYPES={'object':(dict,), 'array':(list,), 'string':(str,), 'boolean':(bool,),
       'null':(type(None),), 'integer':(int,), 'number':(int,float)}


def check_types(value, schema, path, issues):
    if not isinstance(schema,dict): return
    types=schema.get('type',[])
    if isinstance(types,str): types=[types]
    if isinstance(types,list) and types and all(isinstance(t,str) and t in TYPES for t in types):
        if not any(type(value) in TYPES[t] for t in types):
            issues.append(f'{path} expected {"/".join(types)}')
            return
    if isinstance(value,dict):
        required=schema.get('required',[])
        if isinstance(required,list):
            issues.extend(f'{path}.{k} missing' for k in required if isinstance(k,str) and k not in value)
        props=schema.get('properties',{})
        if isinstance(props,dict):
            for key in value.keys() & props.keys():
                check_types(value[key],props[key],f'{path}.{key}',issues)
    elif isinstance(value,list) and isinstance(schema.get('items'),dict):
        for i,item in enumerate(value):
            check_types(item,schema['items'],f'{path}[{i}]',issues)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('case',type=Path)
    ap.add_argument('result',type=Path)
    args=ap.parse_args()
    case=json.loads(args.case.read_bytes())
    result=json.loads(args.result.read_bytes())
    issues=[]
    if not isinstance(result,dict): issues.append('result must be a JSON object')
    else:
        if 'case_id' not in case or case['case_id']!=result.get('case_id'): issues.append('missing or mismatched case_id')
        contract=case.get('output_contract')
        if isinstance(contract,dict) and isinstance(contract.get('schema'),dict):
            contract=contract['schema']
        if isinstance(contract,dict) and isinstance(contract.get('properties'),dict):
            check_types(result,contract,'result',issues)
        else:
            expected=fields(contract)
            if expected is None: issues.append('contract format requires manual inspection against task.md and original case')
            else: issues.extend('missing field: '+f for f in sorted(expected-result.keys()))
    print(json.dumps({'structural_check':'review' if issues else 'pass','issues':issues},ensure_ascii=False))
    raise SystemExit(int(bool(issues)))
