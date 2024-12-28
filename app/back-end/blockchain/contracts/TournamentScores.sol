// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// Keeps the scores of finished tournaments. A tournament can be added once, and never changed or removed.
///
/// Everybody can read a blockchain forever, so it holds no names. A player is a hash that only the game
/// can link to a person, and can forget when that person deletes their account.
contract TournamentScores {
    uint256 private constant PLAYERS = 8;
    uint256 private constant MATCHES = 7;

    struct Tournament {
        uint64 endedAt;
        uint64 recordedAt;
        uint64 blockNumber;
        /// Two scores for each match: four quarter-finals, two semi-finals, then the final.
        uint8[14] scores;
        /// In the order of the bracket: the first two meet in the first quarter-final, and so on.
        bytes32[8] players;
    }

    struct Match {
        bytes32 playerOne;
        bytes32 playerTwo;
        uint8 scoreOne;
        uint8 scoreTwo;
        bytes32 winner;
    }

    event TournamentRecorded(uint256 indexed id, bytes32 indexed champion, uint64 endedAt);

    error NotOwner();
    error AlreadyRecorded(uint256 id);
    error NotRecorded(uint256 id);
    error NoSuchMatch(uint256 number);
    error Draw(uint256 number);
    error MissingPlayer(uint256 seat);

    /// The game server. Nobody else can add scores.
    address public immutable owner;

    uint256[] private ids;
    mapping(uint256 => Tournament) private tournaments;

    constructor() {
        owner = msg.sender;
    }

    function record(uint256 id, uint64 endedAt, bytes32[8] calldata players, uint8[14] calldata scores)
        external
    {
        if (msg.sender != owner) revert NotOwner();
        if (isRecorded(id)) revert AlreadyRecorded(id);
        for (uint256 seat = 0; seat < PLAYERS; seat++) {
            if (players[seat] == 0) revert MissingPlayer(seat);
        }
        for (uint256 number = 0; number < MATCHES; number++) {
            if (scores[2 * number] == scores[2 * number + 1]) revert Draw(number);
        }

        tournaments[id] =
            Tournament(endedAt, uint64(block.timestamp), uint64(block.number), scores, players);
        ids.push(id);
        emit TournamentRecorded(id, getChampion(id), endedAt);
    }

    function isRecorded(uint256 id) public view returns (bool) {
        return tournaments[id].recordedAt != 0;
    }

    function getTournament(uint256 id) external view returns (Tournament memory) {
        return _find(id);
    }

    /// Matches 0 to 3 are the quarter-finals, 4 and 5 the semi-finals, and 6 is the final.
    function getMatch(uint256 id, uint256 number) external view returns (Match memory) {
        if (number >= MATCHES) revert NoSuchMatch(number);
        Tournament storage tournament = _find(id);
        (uint256 one, uint256 two) = _seats(tournament, number);
        return Match(
            tournament.players[one],
            tournament.players[two],
            tournament.scores[2 * number],
            tournament.scores[2 * number + 1],
            tournament.players[_winner(tournament, number)]
        );
    }

    function getChampion(uint256 id) public view returns (bytes32) {
        Tournament storage tournament = _find(id);
        return tournament.players[_winner(tournament, MATCHES - 1)];
    }

    function count() external view returns (uint256) {
        return ids.length;
    }

    /// The id of the first, second, ... recorded tournament, counted from 0.
    function idAt(uint256 index) external view returns (uint256) {
        return ids[index];
    }

    function _find(uint256 id) private view returns (Tournament storage) {
        if (!isRecorded(id)) revert NotRecorded(id);
        return tournaments[id];
    }

    /// Who played a match follows from the scores before it, so a bracket can't contradict itself.
    function _seats(Tournament storage tournament, uint256 number)
        private
        view
        returns (uint256 one, uint256 two)
    {
        if (number < 4) return (2 * number, 2 * number + 1);
        uint256 previous = 2 * (number - 4);
        return (_winner(tournament, previous), _winner(tournament, previous + 1));
    }

    function _winner(Tournament storage tournament, uint256 number) private view returns (uint256) {
        (uint256 one, uint256 two) = _seats(tournament, number);
        return tournament.scores[2 * number] > tournament.scores[2 * number + 1] ? one : two;
    }
}
