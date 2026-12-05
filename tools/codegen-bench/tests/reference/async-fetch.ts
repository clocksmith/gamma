export interface UserData {
  id: number;
  name: string;
  email: string;
}

export async function fetchUserData(userId: number): Promise<UserData> {
  if (typeof userId !== 'number' || Number.isNaN(userId) || userId < 1) {
    throw new Error(`Invalid userId: ${userId}`);
  }
  await new Promise<void>((resolve) => setTimeout(resolve, 300));
  return { id: userId, name: `User ${userId}`, email: `user${userId}@example.com` };
}
