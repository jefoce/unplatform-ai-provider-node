export const READY_STATUS = "ready";

export function staleCount(lists) {
  let count = 0;

  for (const list of Array.isArray(lists) ? lists : []) {
    const models = Array.isArray(list?.data) ? list.data : [];
    for (const model of models) {
      if (model?.status !== READY_STATUS) count += 1;
    }
  }

  return count;
}

export function staleMessage(count) {
  if (count === 1) return "1 Unplatform model is out of date";
  return `${count} Unplatform models are out of date`;
}
