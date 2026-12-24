// Plástico fosco com grão fino. O modelo não tem coordenadas de textura: o grão sai da posição na peça, em metros.
VARYING vec3 lugar;

float sorteio(vec3 p)
{
    p = fract(p * vec3(.1031, .1030, .0973));
    p += dot(p, p.yxz + 33.33);
    return fract((p.x + p.y) * p.z);
}

float grao(vec3 p)
{
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(sorteio(i), sorteio(i + vec3(1, 0, 0)), f.x), mix(sorteio(i + vec3(0, 1, 0)), sorteio(i + vec3(1, 1, 0)), f.x), f.y),
               mix(mix(sorteio(i + vec3(0, 0, 1)), sorteio(i + vec3(1, 0, 1)), f.x), mix(sorteio(i + vec3(0, 1, 1)), sorteio(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void MAIN()
{
    vec3 p = lugar * densidade + 400.0;
    float g = grao(p) * .65 + grao(p * 2.1) * .35 - .5;
    BASE_COLOR = vec4(tom.rgb * (1.0 + g * relevo), 1.0);
    ROUGHNESS = 1.0;
    METALNESS = 0.0;
    SPECULAR_AMOUNT = .02;
}
