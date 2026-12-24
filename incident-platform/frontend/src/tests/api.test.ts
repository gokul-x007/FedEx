import { afterEach, expect, it, vi } from 'vitest';
import { api } from '../api';

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

it('times out a stalled read so monitoring can recover', async () => {
  vi.useFakeTimers();
  vi.spyOn(globalThis, 'fetch').mockImplementation((_input, init) => new Promise((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
  }));
  const request = api.health(new AbortController().signal);
  const assertion = expect(request).rejects.toThrow('Request timed out.');
  await vi.advanceTimersByTimeAsync(12000);
  await assertion;
});

it('cancels a read when its owner aborts', async () => {
  vi.spyOn(globalThis, 'fetch').mockImplementation((_input, init) => new Promise((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
  }));
  const controller = new AbortController();
  const request = api.health(controller.signal);
  const assertion = expect(request).rejects.toMatchObject({ name: 'AbortError' });
  controller.abort();
  await assertion;
});
