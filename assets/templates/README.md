Templates are small crops captured from *your own permissioned footage*.

For MVP, we use template matching on the **center banner** crop to detect:
- spike_planted
- spike_defused

Recommended workflow:
1) Calibrate HUD regions:
   vod-highlighter calibrate-hud --input path/to/vod.mp4 --profile 1920x1080 --timestamp 60 --out configs/hud_profiles.yaml

2) Capture templates at known timestamps:
   vod-highlighter capture-template --input vod.mp4 --profile 1920x1080 --timestamp 812.3 --region center_banner --label spike_planted --out assets/templates/1920x1080/
   vod-highlighter capture-template --input vod.mp4 --profile 1920x1080 --timestamp 945.1 --region center_banner --label spike_defused --out assets/templates/1920x1080/

The templates will be saved as:
- assets/templates/<profile>/spike_planted.png
- assets/templates/<profile>/spike_defused.png

If templates are missing, banner detection is skipped (pipeline still runs).
