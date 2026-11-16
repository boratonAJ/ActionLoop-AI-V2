/* Minimal, explicit typings for the vendored React APIs used in this offline build.
   Application contracts below remain strictly type checked. */
declare namespace JSX {
  interface Element {}
  interface ElementChildrenAttribute { children: {} }
  interface IntrinsicAttributes { key?: string | number }
  interface IntrinsicElements { [tag: string]: any }
}
type ReactNode = JSX.Element | string | number | boolean | null | undefined | ReactNode[];
declare const React: {
  createElement(type: any, props: any, ...children: any[]): JSX.Element;
  Fragment: any;
  useState<S>(initial: S | (() => S)): [S, (value: S | ((previous: S) => S)) => void];
  useEffect(effect: () => void | (() => void), dependencies?: readonly unknown[]): void;
  useMemo<T>(factory: () => T, dependencies: readonly unknown[]): T;
  useCallback<T extends (...args: any[]) => any>(callback: T, dependencies: readonly unknown[]): T;
  useRef<T>(initial: T): { current: T };
  useId(): string;
  useSyncExternalStore<T>(subscribe: (callback: () => void) => () => void, snapshot: () => T): T;
};
declare const ReactDOM: { createRoot(container: Element): { render(node: JSX.Element): void } };
