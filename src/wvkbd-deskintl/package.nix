{
  wvkbd,
}:

wvkbd.overrideAttrs (prev: {
  postPatch = (prev.postPatch or "") + ''
    substituteInPlace config.mk \
      --replace-fail 'LAYOUT = mobintl' 'LAYOUT = deskintl'
  '';

  patches = (prev.patches or [ ]) ++ [ ./add_hide_key.patch ];

  meta = prev.meta // {
    mainProgram = "wvkbd-deskintl";
  };
})
