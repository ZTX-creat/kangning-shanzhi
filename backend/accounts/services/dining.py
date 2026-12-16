from fastapi import HTTPException
from sqlalchemy import select
from ..dining_models import DiningBinding, DiningPreference, DiningInstitution, DiningOffer, DiningOrder, FamilyLink, HealthSubmission
from ..models import MenuStatus

def scope(db, uid, pid):
    from ..dining_models import FamilyScope
    row = db.get(FamilyScope, (uid, pid))
    return row.level if row else 'order'

def ensure_person(db, user, elder_id, access='view'):
    if user.elder and user.elder.id == elder_id:
        return
    if {r.code for r in user.roles} & {'nurse', 'admin'}:
        return
    if 'dietitian' in {r.code for r in user.roles}:
        from .nutrition import ensure_scope
        ensure_scope(db,user,elder_id)
        return
    if 'family' in {r.code for r in user.roles} and db.get(FamilyLink, (user.id, elder_id)):
        levels = ['view', 'manage', 'order']
        if levels.index(scope(db,user.id,elder_id)) < levels.index(access):
            raise HTTPException(403, '当前家属授权范围不足，请由本人调整')
        return
    raise HTTPException(403, '只能操作本人或已授权绑定的长者')

def context(db, elder_id):
    binding = db.get(DiningBinding, elder_id)
    pref = db.get(DiningPreference, elder_id)
    iid = binding.institution_id if binding else (pref.institution_id if pref else None)
    inst = db.get(DiningInstitution, iid) if iid else None
    mode = 'institution' if binding else (pref.mode if pref else None)
    return {'bound': bool(binding), 'institution_id': iid, 'institution_name': inst.name if inst else None,
            'mode': mode, 'address': inst.address if binding and inst else (pref.address if pref else ''),
            'contact': pref.contact if pref else '', 'community_address': inst.address if inst else '',
            'active': bool(inst and inst.active)}

def validate_order(db, elder_id, menu):
    ctx = context(db, elder_id)
    if not ctx['active']:
        raise HTTPException(409, '请先选择可用供餐机构及就餐方式')
    inst = db.get(DiningInstitution, ctx['institution_id'])
    if ctx['mode'] not in {'institution','delivery','community'}:
        raise HTTPException(400, '就餐方式无效')
    if ctx['mode'] == 'delivery' and (not inst.delivery or not ctx['address'] or not ctx['contact']):
        raise HTTPException(400, '该机构不支持送餐，或尚未填写收餐地址和联系人')
    if ctx['mode'] == 'community' and not inst.community:
        raise HTTPException(400, '该机构不支持社区就餐')
    offer = db.get(DiningOffer, (menu.id, inst.id))
    if not offer or not offer.active:
        raise HTTPException(409, '该机构未供应此餐菜单')
    # 未审核的补充限制同样保守过滤；存在文字风险描述时先交专业人员确认。
    pending = db.scalars(select(HealthSubmission).where(HealthSubmission.elder_id == elder_id, HealthSubmission.status == 'pending')).all()
    if any(s.note.strip() for s in pending):
        raise HTTPException(409, '有待核实的健康补充说明，请专业人员审核后再选餐')
    return ctx

def save_fulfillment(db, order, ctx):
    row = db.get(DiningOrder, order.id)
    if row and row.status not in {'submitted','cancelled'}:
        raise HTTPException(409, '此餐已经开始备餐，不能覆盖选餐')
    if not row:
        row = DiningOrder(order_id=order.id)
        db.add(row)
    row.institution_id = ctx['institution_id']
    row.institution_name = ctx['institution_name']
    row.mode = ctx['mode']
    row.address = ctx['community_address'] if ctx['mode'] == 'community' else ctx['address']
    row.contact = ctx['contact']
    row.status = 'submitted'
