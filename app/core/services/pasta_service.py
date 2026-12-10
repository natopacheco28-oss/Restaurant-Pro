"""Servicio del catálogo independiente de pastas."""
from __future__ import annotations
from typing import Any
from app.core.services.validators import ValidationError

DEFAULTS = [
 ("Proteínas","multiple",False,[("Tiras crunchy",0),("Pollo a la plancha",0),("Longaniza local",0),("Chorizo argentino",0),("Tocino",0)]),
 ("Vegetales","multiple",False,[("Calabaza italiana",0),("Champiñones frescos",0),("Brócoli",0),("Cebolla",0),("Zanahoria",0),("Espinaca",0),("Pimiento",0),("Elote",0),("Cilantro",0)]),
 ("Salsas","multiple",False,[("Alfredo",0),("Cheddar",0),("X'catik",0),("Pomodoro",0),("Arrabiata",0),("Chipotle",0),("Champiñones",0),("Pasta al burro",0)]),
 ("Quesos","multiple",False,[("Gouda",0),("Edam de bola",0),("Panela con especias",0),("Cheddar",0),("Mezcla de 4 quesos",0)]),
 ("Aderezos","multiple",False,[("Bufalo",0),("BBQ",0),("Tamarindo chipotle",0),("Mango habanero",0),("Ranch",0)]),
 ("Sazonadores","multiple",False,[("Lemon pepper",0),("Cajun",0)])
]

class PastaService:
    def __init__(self, db: Any, bus: Any):
        self.db, self.bus = db, bus

    def _changed(self):
        if self.bus is not None: self.bus.pastaChanged.emit()

    @staticmethod
    def _name(value, label):
        name = str(value or "").strip()
        if not name: raise ValidationError(f"El nombre de {label} es obligatorio.")
        if len(name) > 80: raise ValidationError("El nombre no puede superar 80 caracteres.")
        return name

    @staticmethod
    def _mode(value):
        mode = str(value or "multiple").lower()
        if mode not in ("single","multiple"):
            raise ValidationError("Tipo de selección inválido.")
        return mode

    def list_categories(self, active_only=False, include_options=True, available_only=False):
        sql = "SELECT * FROM pasta_categories" + (" WHERE active=1" if active_only else "")
        sql += " ORDER BY sort, name COLLATE NOCASE, id"
        result=[]
        for row in self.db.query(sql):
            c=dict(row); c["required"]=bool(c["required"]); c["active"]=bool(c["active"]); c["min_select"]=int(c.get("min_select", 0)); c["max_select"]=int(c.get("max_select", 0))
            c["selection_mode"]=self._mode(c["selection_mode"])
            if include_options:
                q="SELECT * FROM pasta_options WHERE category_id=?"
                if available_only: q+=" AND available=1"
                q+=" ORDER BY sort, name COLLATE NOCASE, id"
                c["options"]=[{**o,"available":bool(o["available"]),
                               "price":round(float(o["price"] or 0),2)}
                              for o in self.db.query(q,(c["id"],))]
            else: c["options"]=[]
            c["option_count"]=len(c["options"]); result.append(c)
        return result

    @staticmethod
    def _selection_limits(mode, required, minimum, maximum):
        mode = PastaService._mode(mode)
        minimum = max(1 if required else 0, int(minimum if minimum is not None else (1 if required else 0)))
        maximum = 1 if mode == "single" else max(0, int(maximum if maximum is not None else 0))
        if maximum > 0 and maximum < minimum:
            raise ValidationError("El máximo de elecciones no puede ser menor que el mínimo.")
        return minimum, maximum

    def create_category(self,name,selection_mode="multiple",required=False,sort=0,active=True,min_select=None,max_select=None):
        mode = self._mode(selection_mode)
        min_select, max_select = self._selection_limits(mode, required, min_select, max_select)
        try:
            cid=self.db.execute(
                "INSERT INTO pasta_categories(name,selection_mode,required,sort,active,min_select,max_select) VALUES(?,?,?,?,?,?,?)",
                (self._name(name,"categoría"),mode,int(bool(required)),int(sort),int(bool(active)),min_select,max_select))
        except Exception as exc:
            if "UNIQUE" in str(exc).upper(): raise ValidationError("Ya existe esa categoría.") from exc
            raise
        self._changed(); return cid

    def update_category(self,cid,name,selection_mode="multiple",required=False,sort=0,active=True,min_select=None,max_select=None):
        mode = self._mode(selection_mode)
        min_select, max_select = self._selection_limits(mode, required, min_select, max_select)
        if not self.db.one("SELECT id FROM pasta_categories WHERE id=?",(int(cid),)):
            raise ValidationError("La categoría ya no existe.")
        try:
            self.db.execute("UPDATE pasta_categories SET name=?,selection_mode=?,required=?,sort=?,active=?,min_select=?,max_select=? WHERE id=?",
                (self._name(name,"categoría"),mode,int(bool(required)),int(sort),int(bool(active)),
                 min_select,max_select,int(cid)))
        except Exception as exc:
            if "UNIQUE" in str(exc).upper(): raise ValidationError("Ya existe esa categoría.") from exc
            raise
        self._changed()

    def delete_category(self,cid):
        self.db.execute("DELETE FROM pasta_categories WHERE id=?",(int(cid),)); self._changed()

    def save_option(self,cid,name,price=0,option_id=None,available=True,sort=0):
        cid=int(cid)
        if not self.db.one("SELECT id FROM pasta_categories WHERE id=?",(cid,)):
            raise ValidationError("Selecciona una categoría válida.")
        name=self._name(name,"opción")
        try: price=round(float(price),2)
        except (TypeError,ValueError) as exc: raise ValidationError("Precio inválido.") from exc
        if price<0: raise ValidationError("El precio no puede ser negativo.")
        try:
            if option_id:
                if not self.db.one("SELECT id FROM pasta_options WHERE id=? AND category_id=?",(int(option_id),cid)):
                    raise ValidationError("La opción ya no existe.")
                self.db.execute("UPDATE pasta_options SET name=?,price=?,available=?,sort=? WHERE id=? AND category_id=?",
                    (name,price,int(bool(available)),int(sort),int(option_id),cid)); oid=int(option_id)
            else:
                oid=self.db.execute("INSERT INTO pasta_options(category_id,name,price,available,sort) VALUES(?,?,?,?,?)",
                    (cid,name,price,int(bool(available)),int(sort)))
        except Exception as exc:
            if "UNIQUE" in str(exc).upper(): raise ValidationError("Ya existe esa opción en la categoría.") from exc
            raise
        self._changed(); return oid

    def delete_option(self,oid):
        self.db.execute("DELETE FROM pasta_options WHERE id=?",(int(oid),)); self._changed()

    def is_pasta_product(self,pid):
        row=self.db.one("""SELECT p.name,c.name AS category_name FROM products p
                           LEFT JOIN categories c ON c.id=p.category_id WHERE p.id=?""",(int(pid),))
        if not row:return False
        return "pasta" in str(row["name"] or "").casefold() or str(row["category_name"] or "").strip().casefold() in ("pasta","pastas")

    def validate_selection(self,selected_ids):
        quantities={}
        if isinstance(selected_ids,dict):
            try: quantities={int(k):int(v) for k,v in selected_ids.items() if int(v or 0)>0}
            except (TypeError,ValueError) as exc: raise ValidationError("Cantidad de opción inválida.") from exc
            if any(q < 1 or q > 99 for q in quantities.values()):
                raise ValidationError("La cantidad por opción debe estar entre 1 y 99.")
            raw=list(quantities)
        elif isinstance(selected_ids,(list,tuple,set)):
            raw=list(selected_ids)
            try: quantities={int(x):1 for x in raw}
            except (TypeError,ValueError) as exc: raise ValidationError("Selección inválida.") from exc
        else: raw=[]
        try: ids=list(dict.fromkeys(int(x) for x in raw))
        except (TypeError,ValueError) as exc: raise ValidationError("Selección inválida.") from exc
        cats=self.list_categories(active_only=True,include_options=True,available_only=True)
        lookup={}; chosen={}
        for c in cats:
            chosen[c["id"]]=[]
            for o in c["options"]: lookup[o["id"]]=(c,o)
        for oid in ids:
            if oid not in lookup: raise ValidationError("Una opción ya no está disponible. Actualiza la selección.")
            c,o=lookup[oid]; chosen[c["id"]].append(o)
        snap=[]
        for c in cats:
            opts=chosen[c["id"]]
            minimum = int(c.get("min_select", 1 if c["required"] else 0))
            maximum = int(c.get("max_select", 1 if c["selection_mode"] == "single" else 0))
            if len(opts) < minimum:
                raise ValidationError(f"Selecciona al menos {minimum} opción(es) en «{c['name']}».")
            if maximum > 0 and len(opts) > maximum:
                raise ValidationError(f"«{c['name']}» permite como máximo {maximum} opción(es).")
            if c["selection_mode"] == "single" and len(opts) > 1:
                raise ValidationError(f"«{c['name']}» permite una sola opción.")
            for o in opts:
                snap.append({"modifier_id":o["id"],"group":c["name"],"option":o["name"],
                             "qty":quantities.get(int(o["id"]),1),"price_delta":round(float(o["price"] or 0),2)})
        return snap

    EXTRA_SUGGESTIONS = [
        ("Camarones", 45.0),
        ("Camarón", 45.0),
        ("Extra de queso", 15.0),
        ("Tocino extra", 12.0),
    ]

    def list_extras(self):
        out = []
        seen = set()
        for name, price in self.EXTRA_SUGGESTIONS:
            key = str(name).strip().casefold()
            if key in seen:
                continue
            seen.add(key)
            out.append({"name": str(name).strip(),
                        "price": round(float(price), 2)})
        return out

    @staticmethod
    def selection_total(snapshot):
        return round(sum(float(x.get("price_delta") or 0)*int(x.get("qty") or 1) for x in (snapshot or [])),2)

    def _legacy_options(self):
        aliases={"pasta":"Pasta","salsa":"Sabor","sabor":"Sabor","aderezo":"Aderezos",
                 "aderezo / extra":"Aderezos","aderezo (aparte)":"Aderezos",
                 "proteina":"Proteínas","proteína":"Proteínas","vegetales":"Vegetales"}
        product=self.db.one("SELECT id FROM products WHERE name='Arma tu pasta' COLLATE NOCASE")
        if not product:return {}
        rows=self.db.query("""SELECT s.name category_name,o.name,o.price_delta,o.available,o.sort
            FROM modifier_sections s JOIN modifier_groups g ON g.id=s.group_id
            JOIN modifier_section_options so ON so.section_id=s.id
            JOIN modifiers o ON o.id=so.modifier_id
            WHERE g.name='Arma tu pasta' COLLATE NOCASE ORDER BY s.sort,o.sort,o.id""")
        migrated={}
        for r in rows:
            label=aliases.get(str(r["category_name"]).strip().casefold())
            if label:migrated.setdefault(label,[]).append((r["name"],float(r["price_delta"] or 0),bool(r["available"]),int(r["sort"] or 0)))
        if not migrated:
            rows=self.db.query("""SELECT g.name category_name,o.name,o.price_delta,o.available,o.sort
                FROM product_modifier_groups pmg JOIN modifier_groups g ON g.id=pmg.group_id
                JOIN modifiers o ON o.group_id=g.id WHERE pmg.product_id=?
                ORDER BY pmg.sort,o.sort,o.id""",(int(product["id"]),))
            for r in rows:
                label=aliases.get(str(r["category_name"]).strip().casefold())
                if label:migrated.setdefault(label,[]).append((r["name"],float(r["price_delta"] or 0),bool(r["available"]),int(r["sort"] or 0)))
        return migrated

    def ensure_defaults(self):
        cat=self.db.one("SELECT id FROM categories WHERE name='Pastas' COLLATE NOCASE")
        catid=int(cat["id"]) if cat else int(self.db.execute("INSERT INTO categories(name,sort) VALUES('Pastas',50)"))
        product=self.db.one("SELECT id FROM products WHERE name='Arma tu pasta' COLLATE NOCASE")
        pid=int(product["id"]) if product else int(self.db.execute(
            "INSERT INTO products(name,price,category_id,available) VALUES('Arma tu pasta',95,?,1)",(catid,)))
        state=self.db.one("SELECT value FROM pasta_config_state WHERE key='defaults_version'")
        if state and str(state.get("value") or "") == "2":
            # Corrige el nombre real del insumo (migración menor, sin reseed).
            self.db.execute("UPDATE pasta_options SET name='Edam de bola' WHERE name='Edam (de bola)'")
            self._changed()
            return {"product_id":pid,"initialized":False}
        # Reinicia el catálogo de pastas con los nuevos insumos solicitados.
        self.db.execute("DELETE FROM pasta_options")
        self.db.execute("DELETE FROM pasta_categories")
        self.db.execute("DELETE FROM pasta_config_state")
        count=self.db.one("SELECT COUNT(*) n FROM pasta_categories")
        migrated={}
        made_c=made_o=0
        for i,(name,mode,required,defaults) in enumerate(DEFAULTS):
            row=self.db.one("SELECT id FROM pasta_categories WHERE name=? COLLATE NOCASE",(name,))
            cid=int(row["id"]) if row else self.create_category(name,mode,required,i*10,True)
            if not row:made_c+=1
            n=self.db.one("SELECT COUNT(*) n FROM pasta_options WHERE category_id=?",(cid,))
            opts=migrated.get(name,[(x,p,True,j*10) for j,(x,p) in enumerate(defaults)])
            if int(n["n"] or 0)==0:
                for x,p,avail,sort in opts:
                    self.save_option(cid,x,p,available=avail,sort=sort); made_o+=1
        self.db.execute("INSERT OR REPLACE INTO pasta_config_state(key,value) VALUES('defaults_version','2')")
        return {"product_id":pid,"categories_created":made_c,"options_created":made_o,
                "legacy_options_migrated":sum(len(v) for v in migrated.values())}
