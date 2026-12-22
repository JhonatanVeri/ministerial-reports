import { localDb } from './local-db';

/** Drafts, queued receipts and the copy kept for offline reading hold names and ID numbers, so they never pass to another person. */
const OWNER = 'mr.data-owner';

export async function hasUnsentWork(): Promise<boolean> {
  try {
    const [drafts, uploads] = await Promise.all([localDb.entries('drafts'), localDb.entries('uploads')]);
    return drafts.length > 0 || uploads.length > 0;
  } catch {
    return false;
  }
}

export async function wipeDeviceData(): Promise<void> {
  try {
    await Promise.all([localDb.clear('drafts'), localDb.clear('uploads'), localDb.clear('cache')]);
  } catch {
    /* nothing stored, or storage unavailable */
  }
}

/** Called on sign in: what somebody else left on this device is removed. */
export async function claimDeviceData(userId: string): Promise<void> {
  const previous = localStorage.getItem(OWNER);
  localStorage.setItem(OWNER, userId);
  if (previous && previous !== userId) await wipeDeviceData();
}
