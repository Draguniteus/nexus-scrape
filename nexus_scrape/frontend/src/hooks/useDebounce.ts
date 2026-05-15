import { useRef, useCallback } from 'react';

export function useDebounce<T extends (...args: Parameters<T>) => void>(fn: T, delay = 400) {
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const debounced = useCallback(
    (...args: Parameters<T>) => {
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => fn(...args), delay);
    },
    [fn, delay],
  );

  return debounced;
}
