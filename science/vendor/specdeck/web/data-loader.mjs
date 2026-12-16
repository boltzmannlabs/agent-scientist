// Decode the server's little-endian transport independently of host endianness.
// NaN is the wire representation of a trace y gap, never a coordinate.
export function decodeArray(bytes, meta, key) {
  if (bytes.byteLength !== meta.lengths[key] * 8)
    throw new Error("Incomplete array: " + meta.id + "." + key);
  const input = new DataView(bytes);
  const values =
    meta.kind === "trace"
      ? new Array(meta.lengths[key])
      : new Float64Array(meta.lengths[key]);
  for (let i = 0; i < values.length; i++) {
    const value = input.getFloat64(i * 8, true);
    if (Number.isNaN(value) && meta.kind === "trace" && key === "y")
      values[i] = null;
    else {
      if (!Number.isFinite(value))
        throw new Error("Non-finite array value: " + meta.id + "." + key);
      values[i] = value;
    }
  }
  return values;
}

// One active selection; immutable dataset identity survives interpretation edits.
// Superseded requests return null even if their transport ignores cancellation.
export function createDatasetLoader(fetcher = fetch) {
  let reportKey, cacheBytes=0,
    controller,
    sequence = 0;
  const cache = new Map();
  return {
    cancel() {
      ++sequence;
      controller?.abort();
    },
    async load(view, session) {
      controller?.abort();
      const active = new AbortController(),
        ticket = ++sequence;
      controller = active;
      const owner=session.report_id ?? session.id;
      if(reportKey!==owner){cache.clear();cacheBytes=0;reportKey=owner;}
      try {
        const pending = new Map();
        const loaded = await Promise.all(
          view.series.map(async ({ dataset_id }) => {
            const meta = session.datasets.find((d) => d.id === dataset_id);
            if (!meta) throw new Error("Unknown dataset: " + dataset_id);
            const key=dataset_id+":"+(meta.fingerprint ?? session.revision);
            if(cache.has(key)){const saved=cache.get(key);cache.delete(key);cache.set(key,saved);return saved.meta===meta?saved.dataset:{...meta,data:saved.data};}
            if(pending.has(key))return pending.get(key);
            const loading=(async()=>{
            const entries = await Promise.all(
              Object.keys(meta.lengths).map(async (key) => {
                const url =
                  "api/arrays/" +
                  encodeURIComponent(meta.id) +
                  "/" +
                  key +
                  "?revision=" +
                  encodeURIComponent(session.revision);
                const response = await fetcher(url, { signal: active.signal });
                if (!response.ok)
                  throw new Error("Could not load " + meta.id + "." + key);
                return [
                  key,
                  decodeArray(await response.arrayBuffer(), meta, key),
                ];
              }),
            );
            const dataset = { ...meta, data: Object.fromEntries(entries) };
            if(ticket===sequence){const bytes=Object.values(meta.lengths).reduce((a,n)=>a+n*8,0);if(bytes<=128*1024*1024){const previous=cache.get(key);if(previous)cacheBytes-=previous.bytes;cache.set(key,{data:dataset.data,bytes,meta,dataset});cacheBytes+=bytes;while(cacheBytes>128*1024*1024){const old=cache.keys().next().value;cacheBytes-=cache.get(old).bytes;cache.delete(old);}}}
            return dataset;
            })();
            pending.set(key,loading);
            return loading;
          }),
        );
        return ticket === sequence ? loaded : null;
      } catch (error) {
        if (ticket !== sequence) return null;
        active.abort();
        throw error;
      }
    },
  };
}
