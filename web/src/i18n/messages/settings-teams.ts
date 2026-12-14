import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/settings-teams.ts. */
export const settingsTeamsMessages = defineMessages("settings-teams", {
  intro: "Teams are how people share: a team's memories go into its members' turns, a conversation can be shared with a team, and agents and connectors can be made available to one. A team gives no rights; those come from groups. In the configuration repository; who is in a team is kept with each user.",
  newTeam: "New team",
  noun: "teams",
  empty: "No teams yet.",
  noMembers: "No members",
  membersList: "Members: {names}",
  membersMore: {
    one: "{count} member: {names} and {more} more",
    other: "{count} members: {names} and {more} more",
  },
  saved: "Saved.",
  deleteTitle: "Delete the team {name}?",
  deleteBody: "Its members leave it, and conversations shared with it are no longer shared. Memories shared with it must be moved or deleted first.",
  idAppliesAtOnce: "id {id} · applies at once",
  appliesAtOnce: "Applies at once.",
  namePlaceholder: "Sales",
  idHint: "The id is made from the name and cannot change later.",
  descriptionPlaceholder: "Who is in it, and what they share",
  members: "Members",
  searchPlaceholder: "Search by name or address",
  nobodyMatches: "Nobody matches.",
  membersHint: "Members see the team's memories and the conversations shared with it, and may write in them.",
});
