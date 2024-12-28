/* The answers of the back end about friends and their messages. */

export interface Person {
  id: number;
  username: string;
  image_url: string | null;
  /** How many pages they have open. */
  is_online: number;
}

export interface Friendship {
  freindship_id: number;
  user: Person;
  is_accepted: boolean;
  /** Whether you asked them. */
  is_user_from: boolean;
  blocked: boolean;
}

export interface FriendsAnswer {
  username: string;
  friends: Friendship[];
}

export interface Message {
  message_id: number;
  sender: string;
  receiver: string;
  message: string;
  timestamp: string;
}

export interface Notifications {
  notifications: { notification_id: number; is_chat_notif: boolean; action_by: string }[];
}
