from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.api.routes import require
from backend.training.service import TrainingService
from backend.training.continuous_worker import ContinuousTrainingWorker
from app.services.intelligence_provider import get_intelligence

router = APIRouter(prefix='/api/training', tags=['training'])


def _training_service() -> TrainingService:
    """Return a TrainingService bound to the canonical singleton."""
    return TrainingService(get_intelligence())


class TrainRequest(BaseModel):
    dataset_id: int


@router.get('/status')
def status(claims=Depends(require('admin', 'developer', 'trainer'))):
    return _training_service().status()


@router.post('/run')
def run(body: TrainRequest, claims=Depends(require('admin', 'developer', 'trainer'))):
    try:
        return _training_service().train_dataset(body.dataset_id, claims.get('sub', 'trainer'))
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    except Exception:
        raise HTTPException(500, detail='Training failed')

_AUTO_WORKER: ContinuousTrainingWorker | None = None


def _get_auto_worker() -> ContinuousTrainingWorker:
    global _AUTO_WORKER
    if _AUTO_WORKER is None:
        _AUTO_WORKER = ContinuousTrainingWorker(get_intelligence())
    return _AUTO_WORKER


import os


@router.get('/auto-sync/status')
def auto_sync_status(claims=Depends(require('admin', 'developer', 'trainer'))):
    return _get_auto_worker().status()


@router.post('/auto-sync/run')
def auto_sync_run(claims=Depends(require('admin', 'developer', 'trainer'))):
    return _get_auto_worker().scan_once()


@router.post('/auto-sync/start')
def auto_sync_start(claims=Depends(require('admin', 'developer', 'trainer'))):
    worker = _get_auto_worker()
    worker.start()
    return worker.status()


@router.post('/auto-sync/stop')
def auto_sync_stop(claims=Depends(require('admin', 'developer', 'trainer'))):
    worker = _get_auto_worker()
    worker.stop()
    return worker.status()


def ensure_auto_training_started() -> None:
    if os.getenv('PYTEST_CURRENT_TEST'):
        return
    enabled = os.getenv('YEMEN_AI_AUTO_TRAIN', 'false').strip().lower()
    if enabled in {'1', 'true', 'yes', 'on'}:
        _get_auto_worker().start()
