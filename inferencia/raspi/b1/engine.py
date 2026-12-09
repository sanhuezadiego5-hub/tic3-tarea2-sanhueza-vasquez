"""Un modelo por proceso. Libera también el runtime al cambiar de modelo."""
import os
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '3')
os.environ.setdefault('TF_NUM_INTRAOP_THREADS', '2')
os.environ.setdefault('TF_NUM_INTEROP_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '2')
import hashlib
import json
from pathlib import Path
import resource
import time
import psutil

MODELS = {'Naive_Bayes': 'Naive Bayes', 'Random_Forest': 'Random Forest',
          'SVM_RBF': 'SVM', 'CNN': 'CNN sobre GAF', 'LSTM': 'LSTM', 'Stacking': 'CNN+LSTM'}


def rss_mb():
    return psutil.Process().memory_info().rss / 1024 ** 2


class Engine:
    def __init__(self, folder, name):
        if name not in MODELS:
            raise ValueError('Modelo desconocido')
        self.name = name
        self.baseline_mb = rss_mb()
        folder = Path(folder)
        manifest = json.loads((folder / 'manifest.json').read_text())
        for filename, digest in manifest['sha256'].items():
            if Path(filename).name != filename or hashlib.sha256((folder / filename).read_bytes()).hexdigest() != digest:
                raise ValueError('Integridad de artefactos incorrecta: ' + filename)
        self.protocol = manifest['protocol']
        self.params = json.loads((folder / 'preprocesamiento.json').read_text())
        self.order = json.loads((folder / 'orden_caracteristicas.json').read_text())
        if (self.params['fs'], self.params['window_samples'], self.params['unit']) != (200, 400, 'g'):
            raise ValueError('Contrato de entrenamiento incompatible')
        import numpy as np
        self.np = np
        from .preprocessing import features, gaf
        self.features, self.gaf = features, gaf
        self.mean = np.array(self.params['mean'], dtype=np.float32)
        self.std = np.array(self.params['std'], dtype=np.float32)
        start = time.perf_counter()
        if name in ('Naive_Bayes', 'Random_Forest', 'SVM_RBF'):
            import joblib
            self.model = joblib.load(folder / (name + '.joblib'))
            if list(self.model.feature_names_in_) != self.order:
                raise ValueError('Características del modelo incompatibles')
            # Una predicción de una ventana: evitar crear 100 tareas de joblib.
            if name == 'Random_Forest':
                self.model.set_params(randomforestclassifier__n_jobs=1)
            self.call = None
        else:
            import tensorflow as tf
            self.model = tf.keras.models.load_model(folder / (name + '.keras'), compile=False)
            self.call = tf.function(lambda x: self.model(x, training=False), reduce_retracing=True)
        self.load_ms = (time.perf_counter() - start) * 1000
        # Calentamiento técnico, sin ajustar pesos ni crear métricas de exactitud.
        self.predict(np.zeros((400, 3), dtype=np.float32))
        self.loaded_mb = rss_mb()

    def predict(self, window):
        np = self.np
        raw = np.asarray(window, dtype=np.float32)
        if raw.shape != (400, 3) or not np.isfinite(raw).all():
            raise ValueError('Se requieren 400×3 valores finitos en g')
        start = time.perf_counter()
        if self.call is None:
            x = self.features(raw, self.order)
            label = int(self.model.predict(x)[0])
            if self.name == 'SVM_RBF':
                # SVC probability=False: no inventar probabilidades o porcentajes.
                scores = self.model.decision_function(x)[0]
                confidence = None
                score = float(scores[list(self.model.classes_).index(label)])
                confidence_kind = 'margen SVM; sin calibración probabilística'
            else:
                probabilities = self.model.predict_proba(x)[0]
                confidence = float(probabilities[list(self.model.classes_).index(label)])
                score = None
                confidence_kind = 'predict_proba; sin calibración adicional'
        else:
            seq = ((raw[None] - self.mean) / self.std).astype(np.float32)
            if self.name == 'LSTM':
                x = seq
            else:
                image = self.gaf(raw, self.params['gaf_limits'])
                x = image if self.name == 'CNN' else (image, seq)
            probabilities = self.call(x).numpy()[0]
            label = int(probabilities.argmax())
            confidence, score = float(probabilities[label]), None
            confidence_kind = 'softmax; sin calibración adicional'
        elapsed = (time.perf_counter() - start) * 1000
        return dict(model=self.name, protocol=self.protocol, class_id=label,
                    activity=self.params['classes'][label], confidence=confidence,
                    confidence_kind=confidence_kind, decision_score=score,
                    inference_ms=elapsed, rss_mb=rss_mb(),
                    peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)


def worker(connection, folder, name):
    try:
        engine = Engine(folder, name)
        connection.send(dict(type='loaded', model=name, protocol=engine.protocol,
                             baseline_mb=engine.baseline_mb, loaded_mb=engine.loaded_mb,
                             delta_mb=engine.loaded_mb-engine.baseline_mb, load_ms=engine.load_ms))
        while True:
            request = connection.recv()
            if request is None:
                break
            result = engine.predict(request.pop('window'))
            connection.send(dict(type='prediction', **request, **result))
    except EOFError:
        pass
    except Exception as error:
        connection.send(dict(type='error', error=f'{type(error).__name__}: {error}'))
    finally:
        connection.close()
