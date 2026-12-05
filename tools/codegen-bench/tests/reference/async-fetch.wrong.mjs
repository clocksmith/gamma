// Bug: the validity check uses < 0, so userId 0 is accepted as valid.
export async function fetchUserData(userId) {
  if (typeof userId !== 'number' || Number.isNaN(userId) || userId < 0) {
    throw new Error(`Invalid userId: ${userId}`);
  }
  await new Promise((resolve) => setTimeout(resolve, 300));
  return { id: userId, name: `User ${userId}`, email: `user${userId}@example.com` };
}
