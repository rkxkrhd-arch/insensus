> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
| 망가뜨린 것 | 파일 | 결과 | 처음 fail 한 시험 |
|---|---|---|---|
| 잃은 줄: 말하는 단말 줄을 안 본다 | `backend/tools/utt_trace/rows.py` | 잡음 | test_removing_one_speaker_line_is_reported_on_every_listener_row[speec |
| 잃은 줄: 듣는 단말 줄을 안 본다 | `backend/tools/utt_trace/rows.py` | 잡음 | test_removing_one_listener_line_is_reported_as_missing[mqtt_recv] |
| 잃은 줄: 옮기지 않는 발화에도 MT 줄을 기대한다 | `backend/tools/utt_trace/rows.py` | 잡음 | test_an_untranslated_utterance_has_no_mt_segments_and_is_not_missing_t |
| 잃은 줄: 아무 줄도 없는 단말을 안 적는다 | `backend/tools/utt_trace/rows.py` | 잡음 | test_a_listener_with_no_line_for_the_utterance_is_reported |
| 구간: 시계 차를 안 뺀다 | `backend/tools/utt_trace/rows.py` | 잡음 | test_a_wrong_clock_changes_the_raw_total_but_not_the_corrected_one |
| 구간: 화면 앱 시각 여유를 없앤다 | `backend/tools/utt_trace/rows.py` | 잡음 | test_a_client_stamp_just_after_the_server_stamp_is_still_tied |
| 시계: 제일 긴 지연을 쓴다 | `backend/tools/utt_trace/clock.py` | 잡음 | test_clock_uses_the_quietest_sample |
| 시계: 부호를 뒤집는다 | `backend/tools/utt_trace/clock.py` | 잡음 | test_clock_estimates_the_offset_from_both_directions |
| 표: p95 를 내림으로 고른다 | `backend/tools/utt_trace/report.py` | 잡음 | test_summary_excludes_empty_values_and_counts_them |
| 읽기: 겹침을 시각으로만 본다 | `backend/tools/utt_trace/lines.py` | 잡음 | test_two_screen_lines_in_the_same_millisecond_are_not_duplicates |
| 원문: EventLog 가 안 지운다 | `backend/contract/eventlog.py` | 잡음 | test_text_is_replaced_by_its_length_by_default |
| 줄: 지나간 시각을 안 찍는다 | `backend/contract/eventlog.py` | 잡음 | test_at_ns_moves_both_clocks_back_by_the_same_amount |
| 줄: utt 에서 세션을 안 읽는다 | `backend/contract/eventlog.py` | 잡음 | test_session_and_turn_come_from_the_utt_key |
| 줄: 못 쓰면 터진다 | `backend/contract/eventlog.py` | 잡음 | test_a_failed_write_does_not_reach_the_caller[error0] |
| 첫 소리: 앞 발화를 안 기다린다 | `backend/device/audio_out.py` | 잡음 | test_the_second_utterance_starts_after_the_first_left_the_tub |
| 첫 소리: 중단한 소리를 위치에서 안 뺀다 | `backend/device/audio_out.py` | 잡음 | test_stop_forgets_marks_and_keeps_positions_right |
| 재생 끝: 다 나갔을 때 다음 pull 을 기다린다 | `backend/device/audio_out.py` | 잡음 | test_mark_last_when_everything_already_left_uses_the_last_sample_time |
| 말 끝: VAD 구간 끝을 안 옮긴다 | `backend/device/device_b.py` | 잡음 | test_speech_end_is_the_vad_end_moved_onto_this_clock |
| 말 끝: 개방의 세션 대신 지금 세션을 쓴다 | `backend/device/device_b.py` | 잡음 | test_a_late_sentence_keeps_the_session_of_its_opening |
| 재생: 표시를 안 켠다 | `backend/device/device_b.py` | 잡음 | test_a_translated_play_writes_every_stage_with_one_key |
| 재생: 키를 받은 때가 아니라 꺼낸 때의 세션으로 만든다 (키 없음) | `backend/device/device_b.py` | 잡음 | test_a_translated_play_writes_every_stage_with_one_key |
| 재생: 첫 소리를 합성 시각으로 찍는다 | `backend/device/play_trace.py` | 잡음 | test_a_translated_play_writes_every_stage_with_one_key |
| 사람용 줄: 재생 줄에 원문을 쓴다 | `backend/device/device_b.py` | 잡음 | test_the_human_play_line_has_no_text_by_default |
| 사람용 줄: 못 넘긴 문장에 원문을 쓴다 | `backend/device/device_b.py` | 잡음 | test_a_sentence_that_could_not_reach_a_shows_no_text |
| 화면: 허용 칸을 안 본다 | `backend/device/screen_ws.py` | 잡음 | test_client_log_keeps_only_known_fields_so_the_text_cannot_slip_in |
| 화면: client.log 를 명령으로 본다 | `backend/device/screen_ws.py` | 잡음 | test_client_log_entries_become_lines_and_do_not_reach_a |
| 화면: 이상한 ev 에 터진다 | `backend/device/screen_ws.py` | 잡음 | test_a_client_log_entry_with_a_strange_ev_does_not_cut_the_screen[ev0] |
| 화면: 결과 줄에 cmd_id 를 안 쓴다 | `backend/device/screen_ws.py` | 잡음 | test_a_result_is_a_screen_result_line_with_the_same_cmd_id |
| A: floor_pub 를 안 쓴다 | `backend/control/node.py` | 잡음 | test_진행자가_보낸_floor_state_는_floor_pub_한_줄이다 |
| A: floor_recv 를 안 쓴다 | `backend/control/node.py` | 잡음 | test_받아들인_floor_state_는_floor_recv_한_줄이다 |
| A: 진짜 B 판에도 원문을 쓴다 | `backend/control/node.py` | 잡음 | test_진짜_B_판은_log_text_없이_보냄_줄에_원문을_안_쓴다 |
| main: A 와 B 에 다른 로그를 준다 | `backend/main.py` | 잡음 | test_a_and_b_get_the_same_event_log - asse... |
| AI: VAD 구간 끝을 안 넘긴다 | `ai/src/interp/common/types.py` | 잡음 | test_utterance_without_a_speech_end_still_has_the_old_shape |

33곳 중 못 잡은 곳 0
