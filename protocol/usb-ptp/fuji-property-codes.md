# Fujifilm PTP vendor property codes

Extracted verbatim from libgphoto2 `camlibs/ptp2/ptp.h` at tag
`libgphoto2-2_5_31-release`. Full source copies are in `reference/` (gitignored).

These are the codes libgphoto2 *knows about*. Which of them a given X-T1 at
firmware 5.52 actually advertises is a separate question, answered by Experiment 2.

```c
#define PTP_DPC_FUJI_FilmSimulation			0xD001
#define PTP_DPC_FUJI_FilmSimulationTune			0xD002
#define PTP_DPC_FUJI_DRangeMode				0xD007
#define PTP_DPC_FUJI_ColorMode				0xD008
#define PTP_DPC_FUJI_ColorSpace				0xD00A
#define PTP_DPC_FUJI_WhitebalanceTune1			0xD00B
#define PTP_DPC_FUJI_WhitebalanceTune2			0xD00C
#define PTP_DPC_FUJI_ColorTemperature			0xD017
#define PTP_DPC_FUJI_Quality				0xD018
#define PTP_DPC_FUJI_RecMode				0xD019 /* LiveViewColorMode? */
#define PTP_DPC_FUJI_LiveViewBrightness			0xD01A
#define PTP_DPC_FUJI_ThroughImageZoom			0xD01B
#define PTP_DPC_FUJI_NoiseReduction			0xD01C
#define PTP_DPC_FUJI_MacroMode				0xD01D
#define PTP_DPC_FUJI_LiveViewStyle			0xD01E
#define PTP_DPC_FUJI_FaceDetectionMode			0xD020
#define PTP_DPC_FUJI_RedEyeCorrectionMode		0xD021
#define PTP_DPC_FUJI_RawCompression			0xD022
#define PTP_DPC_FUJI_GrainEffect			0xD023
#define PTP_DPC_FUJI_SetEyeAFMode			0xD024
#define PTP_DPC_FUJI_FocusPoints			0xD025
#define PTP_DPC_FUJI_MFAssistMode			0xD026
#define PTP_DPC_FUJI_InterlockAEAFArea			0xD027
#define PTP_DPC_FUJI_CommandDialMode			0xD028
#define PTP_DPC_FUJI_Shadowing				0xD029
#define PTP_DPC_FUJI_ExposureIndex			0xD02A
#define PTP_DPC_FUJI_MovieISO				0xD02B
#define PTP_DPC_FUJI_WideDynamicRange			0xD02E
#define PTP_DPC_FUJI_TNumber				0xD02F
#define PTP_DPC_FUJI_Comment				0xD100
#define PTP_DPC_FUJI_SerialMode				0xD101
#define PTP_DPC_FUJI_ExposureDelay			0xD102
#define PTP_DPC_FUJI_PreviewTime			0xD103
#define PTP_DPC_FUJI_BlackImageTone			0xD104
#define PTP_DPC_FUJI_Illumination			0xD105
#define PTP_DPC_FUJI_FrameGuideMode			0xD106
#define PTP_DPC_FUJI_ViewfinderWarning			0xD107
#define PTP_DPC_FUJI_AutoImageRotation			0xD108
#define PTP_DPC_FUJI_DetectImageRotation		0xD109
#define PTP_DPC_FUJI_ShutterPriorityMode1		0xD10A
#define PTP_DPC_FUJI_ShutterPriorityMode2		0xD10B
#define PTP_DPC_FUJI_AFIlluminator			0xD112
#define PTP_DPC_FUJI_Beep				0xD113
#define PTP_DPC_FUJI_AELock				0xD114
#define PTP_DPC_FUJI_ISOAutoSetting1			0xD115
#define PTP_DPC_FUJI_ISOAutoSetting2			0xD116
#define PTP_DPC_FUJI_ISOAutoSetting3			0xD117
#define PTP_DPC_FUJI_ExposureStep			0xD118
#define PTP_DPC_FUJI_CompensationStep			0xD119
#define PTP_DPC_FUJI_ExposureSimpleSet			0xD11A
#define PTP_DPC_FUJI_CenterPhotometryRange		0xD11B
#define PTP_DPC_FUJI_PhotometryLevel1			0xD11C
#define PTP_DPC_FUJI_PhotometryLevel2			0xD11D
#define PTP_DPC_FUJI_PhotometryLevel3			0xD11E
#define PTP_DPC_FUJI_FlashTuneSpeed			0xD11F
#define PTP_DPC_FUJI_FlashShutterLimit			0xD120
#define PTP_DPC_FUJI_BuiltinFlashMode			0xD121
#define PTP_DPC_FUJI_FlashManualMode			0xD122
#define PTP_DPC_FUJI_FlashRepeatingMode1		0xD123
#define PTP_DPC_FUJI_FlashRepeatingMode2		0xD124
#define PTP_DPC_FUJI_FlashRepeatingMode3		0xD125
#define PTP_DPC_FUJI_FlashCommanderMode1		0xD126
#define PTP_DPC_FUJI_FlashCommanderMode2		0xD127
#define PTP_DPC_FUJI_FlashCommanderMode3		0xD128
#define PTP_DPC_FUJI_FlashCommanderMode4		0xD129
#define PTP_DPC_FUJI_FlashCommanderMode5		0xD12A
#define PTP_DPC_FUJI_FlashCommanderMode6		0xD12B
#define PTP_DPC_FUJI_FlashCommanderMode7		0xD12C
#define PTP_DPC_FUJI_ModelingFlash			0xD12D
#define PTP_DPC_FUJI_BKT				0xD12E
#define PTP_DPC_FUJI_BKTChange				0xD12F
#define PTP_DPC_FUJI_BKTOrder				0xD130
#define PTP_DPC_FUJI_BKTSelection			0xD131
#define PTP_DPC_FUJI_AEAFLockButton			0xD132
#define PTP_DPC_FUJI_CenterButton			0xD133
#define PTP_DPC_FUJI_MultiSelectorButton		0xD134
#define PTP_DPC_FUJI_FunctionLock			0xD136
#define PTP_DPC_FUJI_Password				0xD145
#define PTP_DPC_FUJI_ChangePassword			0xD146	/* ? */
#define PTP_DPC_FUJI_CommandDialSetting1		0xD147
#define PTP_DPC_FUJI_CommandDialSetting2		0xD148
#define PTP_DPC_FUJI_CommandDialSetting3		0xD149
#define PTP_DPC_FUJI_CommandDialSetting4		0xD14A
#define PTP_DPC_FUJI_ButtonsAndDials			0xD14B
#define PTP_DPC_FUJI_NonCPULensData			0xD14C
#define PTP_DPC_FUJI_MBD200Batteries			0xD14E
#define PTP_DPC_FUJI_AFOnForMBD200Batteries		0xD14F
#define PTP_DPC_FUJI_FirmwareVersion			0xD153
#define PTP_DPC_FUJI_ShotCount				0xD154
#define PTP_DPC_FUJI_ShutterExchangeCount		0xD155
#define PTP_DPC_FUJI_WorldClock				0xD157
#define PTP_DPC_FUJI_TimeDifference1			0xD158
#define PTP_DPC_FUJI_TimeDifference2			0xD159
#define PTP_DPC_FUJI_Language				0xD15A
#define PTP_DPC_FUJI_FrameNumberSequence		0xD15B
#define PTP_DPC_FUJI_VideoMode				0xD15C
#define PTP_DPC_FUJI_SetUSBMode				0xD15D
#define PTP_DPC_FUJI_CommentWriteSetting		0xD161
#define PTP_DPC_FUJI_BCRAppendDelimiter			0xD162
#define PTP_DPC_FUJI_CommentEx				0xD167
#define PTP_DPC_FUJI_VideoOutOnOff			0xD168
#define PTP_DPC_FUJI_CropMode				0xD16F
#define PTP_DPC_FUJI_LensZoomPos			0xD170
#define PTP_DPC_FUJI_FocusPosition			0xD171
#define PTP_DPC_FUJI_LiveViewImageQuality		0xD173
#define PTP_DPC_FUJI_LiveViewImageSize			0xD174
#define PTP_DPC_FUJI_LiveViewCondition			0xD175
#define PTP_DPC_FUJI_StandbyMode			0xD176
#define PTP_DPC_FUJI_LiveViewExposure			0xD177
#define PTP_DPC_FUJI_LiveViewWhiteBalance		0xD178 /* same values as 0x5005 */
#define PTP_DPC_FUJI_LiveViewWhiteBalanceGain		0xD179
#define PTP_DPC_FUJI_LiveViewTuning			0xD17A
#define PTP_DPC_FUJI_FocusMeteringMode			0xD17C
#define PTP_DPC_FUJI_FocusLength			0xD17D
#define PTP_DPC_FUJI_CropAreaFrameInfo			0xD17E
#define PTP_DPC_FUJI_ResetSetting			0xD17F /* also clean sensor? */
#define PTP_DPC_FUJI_IOPCode				0xD184
#define PTP_DPC_FUJI_TetherRawConditionCode		0xD186
#define PTP_DPC_FUJI_TetherRawCompatibilityCode		0xD187
#define PTP_DPC_FUJI_LightTune				0xD200
#define PTP_DPC_FUJI_ReleaseMode			0xD201
#define PTP_DPC_FUJI_BKTFrame1				0xD202
#define PTP_DPC_FUJI_BKTFrame2				0xD203
#define PTP_DPC_FUJI_BKTStep				0xD204
#define PTP_DPC_FUJI_ProgramShift			0xD205
#define PTP_DPC_FUJI_FocusAreas				0xD206
#define PTP_DPC_FUJI_PriorityMode			0xD207 /* from setprioritymode */
#define PTP_DPC_FUJI_AFStatus				0xD209
#define PTP_DPC_FUJI_DeviceName				0xD20B
#define PTP_DPC_FUJI_MediaRecord			0xD20C /* from capmediarecord */
#define PTP_DPC_FUJI_MediaCapacity			0xD20D
#define PTP_DPC_FUJI_FreeSDRAMImages			0xD20E /* free images in SDRAM */
#define PTP_DPC_FUJI_MediaStatus			0xD211
#define PTP_DPC_FUJI_CurrentState			0xD212
#define PTP_DPC_FUJI_AELock2				0xD213
#define PTP_DPC_FUJI_Copyright				0xD215
#define PTP_DPC_FUJI_Copyright2				0xD216
#define PTP_DPC_FUJI_Aperture				0xD218
#define PTP_DPC_FUJI_ShutterSpeed			0xD219
#define PTP_DPC_FUJI_DeviceError			0xD21B
#define PTP_DPC_FUJI_SensitivityFineTune1		0xD222
#define PTP_DPC_FUJI_SensitivityFineTune2		0xD223
#define PTP_DPC_FUJI_CaptureRemaining			0xD229	/* Movie AF Mode? */
#define PTP_DPC_FUJI_MovieRemainingTime			0xD22A	/* Movie Focus Area? */
#define PTP_DPC_FUJI_ForceMode				0xD230
#define PTP_DPC_FUJI_ShutterSpeed2			0xD240 /* Movie Aperture */
#define PTP_DPC_FUJI_ImageAspectRatio			0xD241
#define PTP_DPC_FUJI_BatteryLevel			0xD242 /* Movie Sensitivity???? */
#define PTP_DPC_FUJI_TotalShotCount			0xD310
#define PTP_DPC_FUJI_HighLightTone			0xD320
#define PTP_DPC_FUJI_ShadowTone				0xD321
#define PTP_DPC_FUJI_LongExposureNR			0xD322
#define PTP_DPC_FUJI_FullTimeManualFocus		0xD323
#define PTP_DPC_FUJI_ISODialHn1				0xD332
#define PTP_DPC_FUJI_ISODialHn2				0xD333
#define PTP_DPC_FUJI_ViewMode1				0xD33F
#define PTP_DPC_FUJI_ViewMode2				0xD340
#define PTP_DPC_FUJI_DispInfoMode			0xD343
#define PTP_DPC_FUJI_LensISSwitch			0xD346
#define PTP_DPC_FUJI_FocusPoint				0xD347
#define PTP_DPC_FUJI_InstantAFMode			0xD34A
#define PTP_DPC_FUJI_PreAFMode				0xD34B
#define PTP_DPC_FUJI_CustomSetting			0xD34C
#define PTP_DPC_FUJI_LMOMode				0xD34D
#define PTP_DPC_FUJI_LockButtonMode			0xD34E
#define PTP_DPC_FUJI_AFLockMode				0xD34F
#define PTP_DPC_FUJI_MicJackMode			0xD350
#define PTP_DPC_FUJI_ISMode				0xD351
#define PTP_DPC_FUJI_DateTimeDispFormat			0xD352
#define PTP_DPC_FUJI_AeAfLockKeyAssign			0xD353
#define PTP_DPC_FUJI_CrossKeyAssign			0xD354
#define PTP_DPC_FUJI_SilentMode				0xD355
#define PTP_DPC_FUJI_PBSound				0xD356
#define PTP_DPC_FUJI_EVFDispAutoRotate			0xD358
#define PTP_DPC_FUJI_ExposurePreview			0xD359
#define PTP_DPC_FUJI_DispBrightness1			0xD35A
#define PTP_DPC_FUJI_DispBrightness2			0xD35B
#define PTP_DPC_FUJI_DispChroma1			0xD35C
#define PTP_DPC_FUJI_DispChroma2			0xD35D
#define PTP_DPC_FUJI_FocusCheckMode			0xD35E
#define PTP_DPC_FUJI_FocusScaleUnit			0xD35F
#define PTP_DPC_FUJI_SetFunctionButton			0xD361
#define PTP_DPC_FUJI_SensorCleanTiming			0xD363
#define PTP_DPC_FUJI_CustomAutoPowerOff			0xD364
#define PTP_DPC_FUJI_FileNamePrefix1			0xD365
#define PTP_DPC_FUJI_FileNamePrefix2			0xD366
#define PTP_DPC_FUJI_BatteryInfo1			0xD36A
#define PTP_DPC_FUJI_BatteryInfo2			0xD36B
#define PTP_DPC_FUJI_LensNameAndSerial			0xD36D
#define PTP_DPC_FUJI_CustomDispInfo			0xD36E
#define PTP_DPC_FUJI_FunctionLockCategory1		0xD36F
#define PTP_DPC_FUJI_FunctionLockCategory2		0xD370
#define PTP_DPC_FUJI_CustomPreviewTime			0xD371
#define PTP_DPC_FUJI_FocusArea1				0xD372
#define PTP_DPC_FUJI_FocusArea2				0xD373
#define PTP_DPC_FUJI_FocusArea3				0xD374
#define PTP_DPC_FUJI_FrameGuideGridInfo1		0xD375
#define PTP_DPC_FUJI_FrameGuideGridInfo2		0xD376
#define PTP_DPC_FUJI_FrameGuideGridInfo3		0xD377
#define PTP_DPC_FUJI_FrameGuideGridInfo4		0xD378
#define PTP_DPC_FUJI_LensUnknownData			0xD38A
#define PTP_DPC_FUJI_LensZoomPosCaps			0xD38C
#define PTP_DPC_FUJI_LensFNumberList			0xD38D
#define PTP_DPC_FUJI_LensFocalLengthList		0xD38E
#define PTP_DPC_FUJI_FocusLimiter			0xD390
#define PTP_DPC_FUJI_FocusArea4				0xD395
#define PTP_DPC_FUJI_InitSequence			0xDF01
#define PTP_DPC_FUJI_AppVersion				0xDF24
```

## Vendor operation codes

```c
#define PTP_VENDOR_FUJI				0x0000000E
#define PTP_OC_FUJI_InitiateMovieCapture		0x9020
#define PTP_OC_FUJI_TerminateMovieCapture		0x9021
#define PTP_OC_FUJI_GetCapturePreview			0x9022
#define PTP_OC_FUJI_SetFocusPoint			0x9026	/* LockS1Lock */
#define PTP_OC_FUJI_ResetFocusPoint			0x9027	/* UnlockS1Lock */
#define PTP_OC_FUJI_GetDeviceInfo			0x902B
#define PTP_OC_FUJI_SetShutterSpeed			0x902C	/* StepShutterSpeed */
#define PTP_OC_FUJI_SetAperture				0x902D	/* StepFNumber */
#define PTP_OC_FUJI_SetExposureCompensation		0x902E	/* StepExposureBias */
#define PTP_OC_FUJI_CancelInitiateCapture		0x9030
#define PTP_OC_FUJI_FmSendObjectInfo			0x9040
#define PTP_OC_FUJI_FmSendObject			0x9041
#define PTP_OC_FUJI_FmSendPartialObject			0x9042
```
