import calendar
from datetime import date, datetime, time as dt_time, timedelta, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import create_engine, func, distinct
from sqlalchemy.orm import sessionmaker

from app.models.crop_field import CropField
from app.models.diagnosis import Diagnosis
from app.models.detected_condition import DetectedLeafCondition
from app.models.leaf_condition import LeafCondition
from app.models.tree import Tree
PERU_TZ = ZoneInfo("America/Lima")

class SqlDiagnosisRepository:

    CONDITIONS = {
        "ARANITA_ROJA": [1],
        "MOSCA_BLANCA": [2,4],
        "QUERESA": [3,7],
        "SALUDABLE": [0, 5],
    }

    def __init__(self, engine):
        self._session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False
        )


     # --------------------------------------------------
    # FECHAS
    # --------------------------------------------------

    def _default_last_six_months(self):
        today = datetime.now(
            ZoneInfo("America/Lima")
        ).date()

        year = today.year
        month = today.month - 6

        while month <= 0:
            month += 12
            year -= 1

        day = min(
            today.day,
            calendar.monthrange(year, month)[1]
        )

        start_date = date(year, month, day)

        return start_date, today

    @staticmethod
    def _parse_date_range(fecha_inicio=None, fecha_fin=None):

        start_datetime = None
        end_datetime = None

        if fecha_inicio:
            start_date = (
                fecha_inicio
                if isinstance(fecha_inicio, date)
                else date.fromisoformat(fecha_inicio)
            )

            start_datetime = datetime.combine(
                start_date,
                dt_time.min,
                tzinfo=PERU_TZ
            ).astimezone(timezone.utc)

        if fecha_fin:
            end_date = (
                fecha_fin
                if isinstance(fecha_fin, date)
                else date.fromisoformat(fecha_fin)
            )

            end_datetime = datetime.combine(
                end_date + timedelta(days=1),
                dt_time.min,
                tzinfo=PERU_TZ
            ).astimezone(timezone.utc)

        return start_datetime, end_datetime

    # --------------------------------------------------
    # CONSULTA BASE
    # --------------------------------------------------

    def _base_query(
        self,
        db,
        condition,
        fecha_inicio=None,
        fecha_fin=None
    ):

        print("========== DIAGNOSIS DEBUG ==========")
        print("Condition:", condition)
        print("Condition IDs:", self.CONDITIONS.get(condition.upper()))
        print("Fecha inicio:", fecha_inicio)
        print("Fecha fin:", fecha_fin)
        print("====================================")

        condition_ids = self.CONDITIONS.get(condition.upper())

        if not condition_ids:
            raise ValueError(
                f"Condición no reconocida: {condition}"
            )

        start_datetime, end_datetime = self._parse_date_range(
            fecha_inicio,
            fecha_fin
        )

        query = (
            db.query(
                Diagnosis,
                Tree,
                CropField,
                DetectedLeafCondition
            )
            .join(
                Tree,
                Tree.id == Diagnosis.id_tree
            )
            .join(
                CropField,
                CropField.id == Tree.crop_field_id
            )
            .join(
                DetectedLeafCondition,
                DetectedLeafCondition.id_diagnosis == Diagnosis.id
            )
            .join(
                LeafCondition,
                LeafCondition.id == DetectedLeafCondition.id_condition
            )
            .filter(
                LeafCondition.id_class_model.in_(condition_ids)
            )
        )

        if start_datetime:
            query = query.filter(
                Diagnosis.created_date >= start_datetime
            )

        if end_datetime:
            query = query.filter(
                Diagnosis.created_date < end_datetime
            )

        return query

    # --------------------------------------------------
    # MÉTRICA 1: CANTIDAD DE REPORTES
    # --------------------------------------------------

        
    def _count_reports(
        self,
        condition,
        fecha_inicio=None,
        fecha_fin=None
    ):
        with self._session_factory() as db:

            base = self._base_query(
                db,
                condition,
                fecha_inicio,
                fecha_fin
            )
            print("Total resultados base:", base.count())
            # 1. Resumen general por parcela
            results = (
                base.with_entities(
                    CropField.id.label("crop_field_id"),
                    CropField.name.label("nombre_parcela"),

                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes"),

                    func.count(
                        distinct(Tree.id)
                    ).label("total_arboles"),

                    func.count(
                        distinct(DetectedLeafCondition.id)
                    ).label("total_detecciones")
                )
                .group_by(
                    CropField.id,
                    CropField.name
                )
                .order_by(CropField.name)
                .all()
            )

            parcelas = []
            parcelas_map = {}

            total_reportes = 0
            total_arboles = 0
            total_detecciones = 0

            for row in results:
                parcela = {
                    "nombre_parcela": row.nombre_parcela,
                    "total_reportes": row.total_reportes,
                    "total_arboles": row.total_arboles,
                    "total_detecciones": row.total_detecciones,
                    "arboles": []
                }

                parcelas.append(parcela)
                parcelas_map[row.crop_field_id] = parcela

                total_reportes += row.total_reportes
                total_arboles += row.total_arboles
                total_detecciones += row.total_detecciones

            # 2. Desglose de reportes por árbol
            tree_results = (
                base.with_entities(
                    CropField.id.label("crop_field_id"),
                    Tree.id.label("tree_id"),
                    Tree.code.label("codigo_arbol"),

                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes"),

                    func.count(
                        distinct(DetectedLeafCondition.id)
                    ).label("total_detecciones")
                )
                .group_by(
                    CropField.id,
                    Tree.id,
                    Tree.code
                )
                .order_by(
                    CropField.id,
                    func.count(
                        distinct(Diagnosis.id)
                    ).desc()
                )
                .all()
            )

            for row in tree_results:
                parcela = parcelas_map.get(row.crop_field_id)

                if parcela is not None:
                    parcela["arboles"].append({
                        "codigo": row.codigo_arbol,
                        "total_reportes": row.total_reportes,
                        "total_detecciones": row.total_detecciones
                    })

            # 3. Árbol o árboles con más reportes en el periodo
            all_trees = [
                {
                    **tree,
                    "nombre_parcela": parcela["nombre_parcela"]
                }
                for parcela in parcelas
                for tree in parcela["arboles"]
            ]

            max_reports = max(
                (tree["total_reportes"] for tree in all_trees),
                default=0
            )

            top_trees = [
                tree for tree in all_trees
                if tree["total_reportes"] == max_reports
            ] if max_reports > 0 else []

            # 4. Resumen diario por fecha y parcela
            daily_results = (
                base.with_entities(
                    func.date(
                        Diagnosis.created_date
                    ).label("fecha"),

                    CropField.id.label("crop_field_id"),
                    CropField.name.label("nombre_parcela"),

                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes"),

                    func.count(
                        distinct(Tree.id)
                    ).label("total_arboles")
                )
                .group_by(
                    func.date(Diagnosis.created_date),
                    CropField.id,
                    CropField.name
                )
                .order_by(
                    func.date(Diagnosis.created_date),
                    CropField.name
                )
                .all()
            )

            resumen_diario_map = {}

            for row in daily_results:

                fecha = row.fecha.isoformat()

                if fecha not in resumen_diario_map:
                    resumen_diario_map[fecha] = {
                        "fecha": fecha,
                        "total_reportes": 0,
                        "total_arboles": 0,
                        "parcelas": []
                    }

                resumen = resumen_diario_map[fecha]

                resumen["total_reportes"] += row.total_reportes
                resumen["total_arboles"] += row.total_arboles

                resumen["parcelas"].append({
                    "nombre_parcela": row.nombre_parcela,
                    "total_reportes": row.total_reportes,
                    "total_arboles": row.total_arboles
                })

            resumen_diario = list(resumen_diario_map.values())
            print("------------------")
            print("resumen_diario:", resumen_diario)
            print("------------------")
            # 5. Resultado final
            return {
                "metric": "REPORT_COUNT",
                "condition": condition,
                "total_reportes": total_reportes,
                "total_arboles": total_arboles,
                "total_detecciones": total_detecciones,
                "parcelas": parcelas,
                "arboles_mas_reportes": top_trees,
                "resumen_diario": resumen_diario,
                "fecha_inicio": fecha_inicio,
                "fecha_fin": fecha_fin
            }


    # --------------------------------------------------
    # MÉTRICA 2: CANTIDAD DE ÁRBOLES AFECTADOS
    # --------------------------------------------------

    def _count_affected_trees(
    self,
    condition,
    fecha_inicio=None,
    fecha_fin=None
    ):
        # Si no se especifica periodo, utilizar los últimos 6 meses.
        if not fecha_inicio and not fecha_fin:
            start_date, end_date = self._default_last_six_months()
            fecha_inicio = start_date.isoformat()
            fecha_fin = end_date.isoformat()

        with self._session_factory() as db:

            base = self._base_query(
                db,
                condition,
                fecha_inicio,
                fecha_fin
            )

            # 1. Resumen general por parcela
            results = (
                base.with_entities(
                    CropField.id.label("crop_field_id"),
                    CropField.name.label("nombre_parcela"),

                    func.count(
                        distinct(Tree.id)
                    ).label("total_arboles"),

                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes")
                )
                .group_by(
                    CropField.id,
                    CropField.name
                )
                .order_by(CropField.name)
                .all()
            )

            parcelas = []
            total_arboles = 0
            total_reportes = 0

            for row in results:
                total_arboles += row.total_arboles
                total_reportes += row.total_reportes

                parcelas.append({
                    "nombre_parcela": row.nombre_parcela,
                    "total_arboles": row.total_arboles,
                    "total_reportes": row.total_reportes
                })

            # 2. Resumen diario por fecha y parcela
            daily_results = (
                base.with_entities(
                    func.date(
                        Diagnosis.created_date
                    ).label("fecha"),

                    CropField.id.label("crop_field_id"),
                    CropField.name.label("nombre_parcela"),

                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes"),

                    func.count(
                        distinct(Tree.id)
                    ).label("total_arboles")
                )
                .group_by(
                    func.date(Diagnosis.created_date),
                    CropField.id,
                    CropField.name
                )
                .order_by(
                    func.date(Diagnosis.created_date),
                    CropField.name
                )
                .all()
            )

            resumen_diario_map = {}

            for row in daily_results:

                fecha = row.fecha.isoformat()

                if fecha not in resumen_diario_map:
                    resumen_diario_map[fecha] = {
                        "fecha": fecha,
                        "total_reportes": 0,
                        "total_arboles": 0,
                        "parcelas": []
                    }

                resumen = resumen_diario_map[fecha]

                resumen["total_reportes"] += row.total_reportes
                resumen["total_arboles"] += row.total_arboles

                resumen["parcelas"].append({
                    "nombre_parcela": row.nombre_parcela,
                    "total_reportes": row.total_reportes,
                    "total_arboles": row.total_arboles
                })

            resumen_diario = list(resumen_diario_map.values())

            return {
                "metric": "TREE_COUNT",
                "condition": condition,
                "total_arboles": total_arboles,
                "total_reportes": total_reportes,
                "parcelas": parcelas,
                "resumen_diario": resumen_diario,
                "fecha_inicio": fecha_inicio,
                "fecha_fin": fecha_fin
            }

    # --------------------------------------------------
    # MÉTRICA 3: EXISTENCIA DE DETECCIONES
    # --------------------------------------------------

    def _check_existence(
        self,
        condition,
        fecha_inicio=None,
        fecha_fin=None
    ):
        with self._session_factory() as db:

            base = self._base_query(
                db,
                condition,
                fecha_inicio,
                fecha_fin
            )

            # 1. Resumen general del periodo
            summary = (
                base.with_entities(
                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes"),

                    func.count(
                        distinct(Tree.id)
                    ).label("total_arboles")
                )
                .first()
            )

            total_reportes = summary.total_reportes or 0
            total_arboles = summary.total_arboles or 0

            # 2. Si no existen registros, devolver resultado vacío
            if total_reportes == 0:
                return {
                    "metric": "EXISTS",
                    "condition": condition,
                    "detectado": False,
                    "total_reportes": 0,
                    "total_arboles": 0,
                    "parcelas": [],
                    "resumen_diario": [],
                    "fecha_inicio": fecha_inicio,
                    "fecha_fin": fecha_fin
                }

            # 3. Resumen por parcela
            parcel_results = (
                base.with_entities(
                    CropField.id.label("crop_field_id"),
                    CropField.name.label("nombre_parcela"),

                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes"),

                    func.count(
                        distinct(Tree.id)
                    ).label("total_arboles")
                )
                .group_by(
                    CropField.id,
                    CropField.name
                )
                .order_by(CropField.name)
                .all()
            )

            parcelas = [
                {
                    "nombre_parcela": row.nombre_parcela,
                    "total_reportes": row.total_reportes,
                    "total_arboles": row.total_arboles
                }
                for row in parcel_results
            ]

            # 4. Resumen diario por fecha y parcela
            daily_results = (
                base.with_entities(
                    func.date(
                        Diagnosis.created_date
                    ).label("fecha"),

                    CropField.id.label("crop_field_id"),
                    CropField.name.label("nombre_parcela"),

                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes"),

                    func.count(
                        distinct(Tree.id)
                    ).label("total_arboles")
                )
                .group_by(
                    func.date(Diagnosis.created_date),
                    CropField.id,
                    CropField.name
                )
                .order_by(
                    func.date(Diagnosis.created_date),
                    CropField.name
                )
                .all()
            )

            resumen_diario_map = {}

            for row in daily_results:

                fecha = row.fecha.isoformat()

                if fecha not in resumen_diario_map:
                    resumen_diario_map[fecha] = {
                        "fecha": fecha,
                        "total_reportes": 0,
                        "total_arboles": 0,
                        "parcelas": []
                    }

                resumen = resumen_diario_map[fecha]

                resumen["total_reportes"] += row.total_reportes
                resumen["total_arboles"] += row.total_arboles

                resumen["parcelas"].append({
                    "nombre_parcela": row.nombre_parcela,
                    "total_reportes": row.total_reportes,
                    "total_arboles": row.total_arboles
                })

            resumen_diario = list(resumen_diario_map.values())

            # 5. Resultado final
            return {
                "metric": "EXISTS",
                "condition": condition,
                "detectado": True,
                "total_reportes": total_reportes,
                "total_arboles": total_arboles,
                "parcelas": parcelas,
                "resumen_diario": resumen_diario,
                "fecha_inicio": fecha_inicio,
                "fecha_fin": fecha_fin
            }


    # --------------------------------------------------
    # MÉTRICA 4: ÁRBOL CON MÁS REGISTROS
    # --------------------------------------------------

    def _get_top_tree(
        self,
        condition,
        fecha_inicio=None,
        fecha_fin=None
    ):

        with self._session_factory() as db:

            base = self._base_query(
                db,
                condition,
                fecha_inicio,
                fecha_fin
            )

            results = (
                base.with_entities(
                    Tree.id.label("tree_id"),
                    Tree.code.label("codigo_arbol"),
                    CropField.name.label("nombre_parcela"),

                    func.count(
                        distinct(Diagnosis.id)
                    ).label("total_reportes"),

                    func.count(
                        distinct(DetectedLeafCondition.id)
                    ).label("total_hojas")
                )
                .group_by(
                    Tree.id,
                    Tree.code,
                    CropField.name
                )
                .order_by(
                    func.count(
                        distinct(Diagnosis.id)
                    ).desc(),
                    Tree.id.asc()
                )
                .limit(1)
                .all()
            )

            if not results:
                return {
                    "metric": "TOP_TREE",
                    "condition": condition,
                    "encontrado": False,
                    "arbol": None,
                    "fecha_inicio": fecha_inicio,
                    "fecha_fin": fecha_fin
                }

            row = results[0]

            return {
                "metric": "TOP_TREE",
                "condition": condition,
                "encontrado": True,
                "arbol": {
                    "id": row.tree_id,
                    "codigo": row.codigo_arbol,
                    "nombre_parcela": row.nombre_parcela,
                    "total_reportes": row.total_reportes,
                    "total_hojas_con_condicion": row.total_hojas
                },
                "fecha_inicio": fecha_inicio,
                "fecha_fin": fecha_fin
            }

    # --------------------------------------------------
    # PUNTO DE ENTRADA ÚNICO
    # --------------------------------------------------

    def query_diagnosis_analytics(
        self,
        metric: str,
        condition: str,
        fecha_inicio=None,
        fecha_fin=None
    ):

        handlers = {
            "REPORT_COUNT": self._count_reports,
            "TREE_COUNT": self._count_affected_trees,
            "EXISTS": self._check_existence,
            "TOP_TREE": self._get_top_tree
        }

        handler = handlers.get(metric.upper())

        if handler is None:
            raise ValueError(
                f"Métrica no reconocida: {metric}"
            )

        return handler(
            condition=condition,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin
        )


    def count_diagnosis_reports(
    self,
    condition: str,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None
    ) -> dict:

        conditions_ids = self.CONDITIONS.get(condition.upper())

        if not conditions_ids:
            raise ValueError(f"Condición no reconocida: {condition}")

        # Convertir fechas YYYY-MM-DD a datetime con zona horaria UTC.
        start_datetime = None
        end_datetime = None

        if fecha_inicio:
            start_date = date.fromisoformat(fecha_inicio)
            start_datetime = datetime.combine(
                start_date,
                dt_time.min,
                tzinfo=timezone.utc
            )

        if fecha_fin:
            end_date = date.fromisoformat(fecha_fin)
            end_datetime = datetime.combine(
                end_date + timedelta(days=1),
                dt_time.min,
                tzinfo=timezone.utc
            )

        with self._session_factory() as db:

            query = (
                db.query(
                    CropField.id.label("crop_field_id"),
                    CropField.name.label("nombre_parcela"),
                    func.date(Diagnosis.created_date).label("fecha"),
                    func.count(
                        distinct(Tree.id)
                    ).label("arboles_con_condicion"),
                    func.count(
                        DetectedLeafCondition.id
                    ).label("total_hojas_con_condicion")
                )
                .join(Tree, Tree.id == Diagnosis.id_tree)
                .join(CropField, CropField.id == Tree.crop_field_id)
                .join(
                    DetectedLeafCondition,
                    DetectedLeafCondition.id_diagnosis == Diagnosis.id
                )
                .join(
                    LeafCondition,
                    LeafCondition.id == DetectedLeafCondition.id_condition
                )
                .filter(LeafCondition.id_class_model.in_(conditions_ids))
            )

            if start_datetime:
                query = query.filter(
                    Diagnosis.created_date >= start_datetime
                )

            if end_datetime:
                query = query.filter(
                    Diagnosis.created_date < end_datetime
                )

            results = (
                query
                .group_by(
                    CropField.id,
                    CropField.name,
                    func.date(Diagnosis.created_date)
                )
                .order_by(
                    CropField.name,
                    func.date(Diagnosis.created_date)
                )
                .all()
            )

            parcelas = {}

            for row in results:

                if row.crop_field_id not in parcelas:
                    parcelas[row.crop_field_id] = {
                        "nombre_parcela": row.nombre_parcela,
                        "reportes": []
                    }

                parcelas[row.crop_field_id]["reportes"].append({
                    "condicion": condition.upper(),
                    "arboles_con_hojas_con_condicion": row.arboles_con_condicion,
                    "total_hojas_con_condicion_detectada": row.total_hojas_con_condicion,
                    "fecha": row.fecha.isoformat()
                })
            print("parcelas:", parcelas)
            print()
            return {
                "parcelas": list(parcelas.values()),
                "fecha_inicio": fecha_inicio,
                "fecha_fin": fecha_fin
            }
