"""Operaciones de Parte A, con float32, orden y parámetros preservados."""
import numpy as np
import pandas as pd


def features(window, order):
    magnitude = np.linalg.norm(window, axis=1)
    result = {}
    for name, signal in dict(x=window[:, 0], y=window[:, 1], z=window[:, 2], mag=magnitude).items():
        result[f'{name}_media'] = signal.mean()
        result[f'{name}_std'] = signal.std()
        result[f'{name}_min'] = signal.min()
        result[f'{name}_max'] = signal.max()
        result[f'{name}_rango'] = signal.max() - signal.min()
        result[f'{name}_rms'] = np.sqrt(np.mean(signal ** 2))
        spectrum = np.abs(np.fft.rfft(signal - signal.mean()))
        frequencies = np.fft.rfftfreq(len(signal), d=1 / 200)
        result[f'{name}_frec_dom'] = frequencies[spectrum.argmax()]
        result[f'{name}_energia'] = np.sum(spectrum ** 2) / len(signal)
    with np.errstate(invalid='ignore', divide='ignore'):
        correlation = np.nan_to_num(np.corrcoef(window.T))
    result['corr_xy'], result['corr_xz'], result['corr_yz'] = correlation[0, 1], correlation[0, 2], correlation[1, 2]
    if list(result) != order:
        raise ValueError('El orden de características difiere de Parte A')
    return pd.DataFrame([result], columns=order)


def gaf(window, limits):
    channels = []
    for axis in range(3):
        signal = np.array([part.mean() for part in np.array_split(window[:, axis], 32)])
        low, high = limits[axis]
        signal = np.clip((signal - low) / (high - low + 1e-8), 0, 1)
        phi = np.arccos(signal)
        channels.append(np.cos(phi[:, None] + phi[None, :]))
    return np.stack(channels, axis=-1).astype(np.float32)[None]
