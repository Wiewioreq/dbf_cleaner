import os
import shutil
import logging
from logging.handlers import RotatingFileHandler
from typing import Callable, Optional, Dict, Any
from datetime import datetime

import dbf  # type: ignore

from .models import AnalysisResult
from .utils import parse_dt, find_dt_field, is_locked
from .config import load_config

ProgressCB = Optional[Callable[[int], None]]  # percent 0..100


class DBFProcessor:
    def __init__(self, log_dir: str = 'logs', logger: Optional[logging.Logger] = None):
        self.cfg = load_config()
        self.log_dir = log_dir
        os.makedirs(self.log_dir, exist_ok=True)
        self.logger = logger or self._build_logger()

    def _build_logger(self) -> logging.Logger:
        logger = logging.getLogger('dbfcleaner')
        logger.setLevel(getattr(logging, self.cfg['log_level']))

        # avoid duplicate handlers
        if logger.handlers:
            return logger

        log_path = os.path.join(self.log_dir, 'cleaner.log')
        rh = RotatingFileHandler(
            log_path,
            maxBytes=int(self.cfg['log_max_bytes']),
            backupCount=int(self.cfg['log_backups'])
        )
        fmt = logging.Formatter('%(asctime)s | %(levelname)s | %(message)s')
        rh.setFormatter(fmt)
        logger.addHandler(rh)

        ch = logging.StreamHandler()
        ch.setFormatter(fmt)
        logger.addHandler(ch)
        return logger

    # -------------------- helpers --------------------
    def prechecks(self, path: str) -> None:
        if not os.path.isfile(path):
            raise FileNotFoundError(f'File not found: {path}')
        if is_locked(path):
            raise PermissionError(f'File appears to be in use/locked: {path}')

    # -------------------- analyze (as in original) --------------------
    def analyze(self, path: str, cutoff: datetime, progress_cb: ProgressCB = None) -> AnalysisResult:
        self.prechecks(path)
        self.logger.info('Analyze start | file=%s | cutoff=%s', path, cutoff.strftime('%Y-%m-%d'))

        table = dbf.Table(path)
        table.open(mode=dbf.READ_ONLY)

        try:
            dt_col = find_dt_field(table)
            if dt_col is None:
                cols = ", ".join(table.field_names)
                raise RuntimeError(f"Column 'Dt' not found. Available columns: {cols}")

            total = len(table)
            to_recall = []
            to_remove = 0
            not_marked = 0
            parse_fail = 0

            for i, record in enumerate(table):
                if progress_cb and (i % 997 == 0):
                    progress_cb(int(i * 100 / max(total, 1)))

                is_deleted = dbf.is_deleted(record)
                try:
                    raw_val = getattr(record, dt_col)
                except Exception:
                    raw_val = None
                dt_val = parse_dt(raw_val)

                if dt_val is None:
                    parse_fail += 1

                if is_deleted:
                    if dt_val is not None and dt_val.date() >= cutoff.date():
                        to_recall.append(i)
                    else:
                        to_remove += 1
                else:
                    not_marked += 1

            self.logger.info(
                'Analyze done | total=%d marked=%d recall=%d remove=%d remaining=%d parse_fail=%d',
                total, len(to_recall) + to_remove, len(to_recall), to_remove, len(to_recall) + not_marked, parse_fail
            )

            return AnalysisResult(
                path=path,
                dt_col=dt_col,
                total=total,
                to_recall=to_recall,
                to_remove=to_remove,
                not_marked=not_marked,
                parse_fail=parse_fail,
            )
        finally:
            table.close()

    # -------------------- diagnose (as in original) --------------------
    def diagnose(self, path: str) -> Dict[str, Any]:
        self.prechecks(path)

        table = dbf.Table(path)
        table.open(mode=dbf.READ_ONLY)

        out: Dict[str, Any] = {
            "path": path,
            "total": len(table),
            "fields": list(table.field_names),
            "structure": [],
            "dt_col": None,
            "samples": [],
            "parse_ok": 0,
            "parse_fail": 0,
        }

        try:
            try:
                out["structure"] = list(table.structure())
            except Exception as e:
                out["structure"] = [f"Could not read structure: {e}"]

            dt_col = find_dt_field(table)
            out["dt_col"] = dt_col

            if dt_col is None:
                if len(table) > 0:
                    rec0 = table[0]
                    fields_dump = []
                    for fn in table.field_names:
                        try:
                            val = getattr(rec0, fn, "N/A")
                            fields_dump.append((fn, repr(val), type(val).__name__))
                        except Exception as ex:
                            fields_dump.append((fn, f"ERROR: {ex}", "ERROR"))
                    out["samples"] = [("first_record_all_fields", fields_dump)]
                return out

            sample_count = min(5, len(table))
            for i in range(sample_count):
                try:
                    record = table[i]
                    is_del = dbf.is_deleted(record)
                    try:
                        raw_val = getattr(record, dt_col)
                    except Exception:
                        raw_val = "GETATTR_FAILED"
                    parsed = parse_dt(raw_val)
                    out["samples"].append({
                        "index": i,
                        "raw": repr(raw_val),
                        "type": type(raw_val).__name__,
                        "parsed": parsed,
                        "deleted": is_del,
                    })
                except Exception as e:
                    out["samples"].append({"index": i, "error": str(e)})

            if len(table) > sample_count:
                try:
                    record = table[-1]
                    is_del = dbf.is_deleted(record)
                    raw_val = getattr(record, dt_col)
                    parsed = parse_dt(raw_val)
                    out["samples"].append({
                        "index": len(table) - 1,
                        "last": True,
                        "raw": repr(raw_val),
                        "type": type(raw_val).__name__,
                        "parsed": parsed,
                        "deleted": is_del,
                    })
                except Exception as e:
                    out["samples"].append({"index": "last", "error": str(e)})

            parse_ok = 0
            parse_fail = 0
            for record in table:
                try:
                    raw_val = getattr(record, dt_col)
                    if parse_dt(raw_val) is not None:
                        parse_ok += 1
                    else:
                        parse_fail += 1
                except Exception:
                    parse_fail += 1

            out["parse_ok"] = parse_ok
            out["parse_fail"] = parse_fail
            return out
        finally:
            table.close()

    # -------------------- clean (as in original) --------------------
    def clean(self, analysis: AnalysisResult, progress_cb: ProgressCB = None) -> Dict[str, int]:
        path = analysis.path
        self.prechecks(path)
        self.logger.info('Clean start | file=%s', path)

        if analysis.to_remove == 0 and len(analysis.to_recall) == 0:
            self.logger.info('Nothing to do')
            return {"recalled_count": 0, "removed_count": 0, "final_count": analysis.total}

        # Backup
        bak_path = path + ".bak"
        if self.cfg.get('backup', True):
            shutil.copy2(path, bak_path)
            self.logger.info('Backup created | %s', bak_path)

        table = dbf.Table(path)
        table.open(mode=dbf.READ_WRITE)

        recalled_count = 0
        try:
            total_recall = len(analysis.to_recall)
            for n, idx in enumerate(analysis.to_recall):
                record = table[idx]
                if dbf.is_deleted(record):
                    dbf.undelete(record)
                    recalled_count += 1
                if progress_cb and total_recall:
                    progress_cb(int((n + 1) * 50 / total_recall))

            table.pack()
            self.logger.info('Packed | removed=%d', analysis.to_remove)

            final_count = len(table)
        finally:
            table.close()

        if progress_cb:
            progress_cb(100)

        self.logger.info('Clean done | final_records=%d recalled=%d', final_count, recalled_count)
        return {
            "recalled_count": recalled_count,
            "removed_count": analysis.to_remove,
            "final_count": final_count,
        }