# Retour de l'encadrante : améliorations par l'information

Généré par `python retour_encadrante.py --report`. Choix faits sur la validation ; test une fois. Projets de développement : Ant, Camel. Projets réservés : analyse complémentaire (leurs résultats ont déjà été vus à l'étape 5).

## xalan (test 2.7 : 909 classes, 898 défectueuses ; 48 nouvelles, dont 47 défectueuses ; 44 réellement créées depuis la version précédente, dont 43 défectueuses)

Classes nouvelles du test : 91,7 % ont un historique Git (vue évolutive non masquée), âge médian 233,500 jours, 1,500 commits médians depuis la création.

| Config. | Modèle | AP val. (fusion) | AP | Δ AP vs R0 (p) | AP nouv. / anc. / vraies nouv. | R@10 | R@20 (LOC lues) | R@30 | R@20 nouv. / anc. | Popt |
|---|---|---|---|---|---|---|---|---|---|---|
| R0 | Fusion | 0,729 | 0,999 | — | 0,996 / 0,999 / 0,997 | 0,463 | 0,636 (19,9 %) | 0,733 | 0,404 / 0,650 | 0,916 |
| R0 | LR |  | 0,999 | — | 0,996 / 0,999 / 0,998 | 0,566 | 0,706 (20,0 %) | 0,800 | 0,468 / 0,716 | 0,988 |
| R0 | ET |  | 1,000 | — | 0,995 / 1,000 / 0,996 | 0,569 | 0,710 (20,0 %) | 0,801 | 0,511 / 0,722 | 0,994 |
| R0 | RF |  | 1,000 | — | 0,996 / 1,000 / 0,997 | 0,548 | 0,707 (19,9 %) | 0,802 | 0,489 / 0,718 | 0,991 |
| P1+P2+P3-both | Fusion | 0,668 | 0,996 | -0,003 (0,000) | 0,997 / 0,996 / 0,998 | 0,551 | 0,704 (19,9 %) | 0,794 | 0,489 / 0,709 | 0,986 |
| P1+P2+P3-both | LR |  | 0,996 | -0,003 (0,000) | 0,996 / 0,996 / 0,998 | 0,541 | 0,700 (20,0 %) | 0,788 | 0,489 / 0,709 | 0,982 |
| P1+P2+P3-both | ET |  | 0,999 | -0,000 (0,000) | 0,994 / 1,000 / 0,995 | 0,560 | 0,708 (20,0 %) | 0,802 | 0,511 / 0,717 | 0,993 |
| P1+P2+P3-both | RF |  | 0,999 | -0,001 (0,000) | 0,996 / 0,999 / 0,997 | 0,556 | 0,706 (20,0 %) | 0,802 | 0,511 / 0,716 | 0,990 |
| ref | ManualUp |  | 0,978 | — | 0,941 / 0,980 / 0,935 | 0,575 | 0,718 (20,0 %) | 0,805 | 0,511 / 0,725 | 0,999 |
| ref | CBS+ |  | 0,998 | — | 0,996 / 0,998 / 0,997 | 0,200 | 0,298 (19,9 %) | 0,356 | 0,234 / 0,295 | 0,394 |
| ref | EALR |  | 0,997 | — | 1,000 / 0,997 / 0,999 | 0,450 | 0,543 (19,9 %) | 0,677 | 0,362 / 0,550 | 0,888 |
| ref | LR-AutoSpearman |  | 0,998 | — | 0,996 / 0,998 / 0,997 | 0,569 | 0,716 (20,0 %) | 0,803 | 0,511 / 0,723 | 0,992 |

| Fusion contre ExtraTrees (mêmes entrées) | Δ AP [IC 95 %] (p) |
|---|---|
| R0__Fusion vs ET | -0,001 [-0,001 ; -0,000] (0,000) |
| P1+P2+P3-both__Fusion vs ET | -0,003 [-0,005 ; -0,001] (0,000) |

LR AutoSpearman : variables gardées sur l'entraînement = dit, noc, lcom, ca, ce, npm, lcom3, dam, moa, ic, amc, avg_cc.

## xerces (test 1.4.4 : 588 classes, 437 défectueuses ; 260 nouvelles, dont 228 défectueuses ; 3 réellement créées depuis la version précédente, dont 3 défectueuses)

Classes nouvelles du test : 1,2 % ont un historique Git (vue évolutive non masquée), âge médian 0,000 jours, 0,000 commits médians depuis la création.

| Config. | Modèle | AP val. (fusion) | AP | Δ AP vs R0 (p) | AP nouv. / anc. / vraies nouv. | R@10 | R@20 (LOC lues) | R@30 | R@20 nouv. / anc. | Popt |
|---|---|---|---|---|---|---|---|---|---|---|
| R0 | Fusion | 0,348 | 0,850 | — | 0,887 / 0,680 / — | 0,648 | 0,787 (20,0 %) | 0,858 | 0,772 / 0,742 | 0,978 |
| R0 | LR |  | 0,728 | — | 0,847 / 0,586 / — | 0,455 | 0,579 (19,8 %) | 0,643 | 0,732 / 0,364 | 0,774 |
| R0 | ET |  | 0,717 | — | 0,811 / 0,642 / — | 0,618 | 0,764 (19,9 %) | 0,851 | 0,768 / 0,689 | 0,967 |
| R0 | RF |  | 0,815 | — | 0,809 / 0,777 / — | 0,577 | 0,741 (19,8 %) | 0,817 | 0,768 / 0,660 | 0,949 |
| P1+P2+P3-both | Fusion | 0,320 | 0,822 | -0,028 (0,000) | 0,877 / 0,677 / — | 0,650 | 0,787 (20,0 %) | 0,858 | 0,772 / 0,746 | 0,978 |
| P1+P2+P3-both | LR |  | 0,682 | -0,046 (0,000) | 0,801 / 0,657 / — | 0,629 | 0,771 (19,9 %) | 0,854 | 0,768 / 0,708 | 0,969 |
| P1+P2+P3-both | ET |  | 0,625 | -0,092 (0,000) | 0,785 / 0,573 / — | 0,632 | 0,780 (20,0 %) | 0,856 | 0,772 / 0,708 | 0,973 |
| P1+P2+P3-both | RF |  | 0,577 | -0,238 (0,000) | 0,786 / 0,457 / — | 0,620 | 0,773 (19,8 %) | 0,858 | 0,772 / 0,684 | 0,969 |
| ref | ManualUp |  | 0,623 | — | 0,818 / 0,504 / — | 0,652 | 0,787 (19,9 %) | 0,858 | 0,772 / 0,746 | 0,979 |
| ref | CBS+ |  | 0,775 | — | 0,921 / 0,631 / — | 0,243 | 0,288 (19,7 %) | 0,311 | 0,311 / 0,249 | 0,584 |
| ref | EALR |  | 0,882 | — | 0,931 / 0,822 / — | 0,272 | 0,380 (19,0 %) | 0,526 | 0,386 / 0,321 | 0,677 |
| ref | LR-AutoSpearman |  | 0,754 | — | 0,903 / 0,608 / — | 0,627 | 0,762 (19,9 %) | 0,838 | 0,759 / 0,708 | 0,962 |

| Fusion contre ExtraTrees (mêmes entrées) | Δ AP [IC 95 %] (p) |
|---|---|
| R0__Fusion vs ET | +0,133 [+0,100 ; +0,167] (0,000) |
| P1+P2+P3-both__Fusion vs ET | +0,197 [+0,165 ; +0,229] (0,000) |

LR AutoSpearman : variables gardées sur l'entraînement = dit, noc, lcom, ca, ce, lcom3, moa, cam, cbm, avg_cc.

## poi (test 3.0 : 442 classes, 281 défectueuses ; 60 nouvelles, dont 20 défectueuses ; 42 réellement créées depuis la version précédente, dont 16 défectueuses)

Classes nouvelles du test : 96,7 % ont un historique Git (vue évolutive non masquée), âge médian 436,450 jours, 2,000 commits médians depuis la création.

| Config. | Modèle | AP val. (fusion) | AP | Δ AP vs R0 (p) | AP nouv. / anc. / vraies nouv. | R@10 | R@20 (LOC lues) | R@30 | R@20 nouv. / anc. | Popt |
|---|---|---|---|---|---|---|---|---|---|---|
| R0 | Fusion | 0,755 | 0,758 | — | 0,600 / 0,788 / 0,670 | 0,349 | 0,544 (19,9 %) | 0,676 | 0,450 / 0,556 | 0,902 |
| R0 | LR |  | 0,710 | — | 0,519 / 0,745 / 0,606 | 0,349 | 0,537 (19,9 %) | 0,658 | 0,400 / 0,548 | 0,893 |
| R0 | ET |  | 0,770 | — | 0,482 / 0,788 / 0,511 | 0,349 | 0,534 (19,9 %) | 0,662 | 0,400 / 0,548 | 0,866 |
| R0 | RF |  | 0,818 | — | 0,507 / 0,838 / 0,678 | 0,345 | 0,537 (19,8 %) | 0,665 | 0,400 / 0,548 | 0,881 |
| P1+P2+P3-both | Fusion | 0,839 | 0,678 | -0,080 (0,008) | 0,408 / 0,723 / 0,448 | 0,267 | 0,423 (19,7 %) | 0,530 | 0,300 / 0,433 | 0,716 |
| P1+P2+P3-both | LR |  | 0,687 | -0,024 (0,392) | 0,471 / 0,699 / 0,541 | 0,331 | 0,505 (19,9 %) | 0,616 | 0,250 / 0,513 | 0,845 |
| P1+P2+P3-both | ET |  | 0,769 | -0,001 (0,941) | 0,599 / 0,787 / 0,730 | 0,367 | 0,552 (19,9 %) | 0,669 | 0,350 / 0,556 | 0,895 |
| P1+P2+P3-both | RF |  | 0,732 | -0,086 (0,000) | 0,448 / 0,775 / 0,475 | 0,349 | 0,527 (19,9 %) | 0,641 | 0,350 / 0,540 | 0,881 |
| ref | ManualUp |  | 0,475 | — | 0,236 / 0,525 / 0,279 | 0,356 | 0,544 (19,9 %) | 0,673 | 0,400 / 0,556 | 0,901 |
| ref | CBS+ |  | 0,842 | — | 0,609 / 0,869 / 0,723 | 0,320 | 0,473 (19,9 %) | 0,577 | 0,300 / 0,487 | 0,722 |
| ref | EALR |  | 0,840 | — | 0,552 / 0,865 / 0,680 | 0,242 | 0,466 (19,9 %) | 0,573 | 0,300 / 0,483 | 0,783 |
| ref | LR-AutoSpearman |  | 0,802 | — | 0,423 / 0,866 / 0,475 | 0,363 | 0,541 (19,9 %) | 0,680 | 0,400 / 0,548 | 0,900 |

| Fusion contre ExtraTrees (mêmes entrées) | Δ AP [IC 95 %] (p) |
|---|---|
| R0__Fusion vs ET | -0,012 [-0,060 ; +0,038] (0,679) |
| P1+P2+P3-both__Fusion vs ET | -0,090 [-0,129 ; -0,051] (0,000) |

LR AutoSpearman : variables gardées sur l'entraînement = dit, noc, lcom, ca, ce, lcom3, dam, moa, cam, ic, amc, avg_cc.

## synapse (test 1.2 : 256 classes, 86 défectueuses ; 37 nouvelles, dont 13 défectueuses ; 37 réellement créées depuis la version précédente, dont 13 défectueuses)

Classes nouvelles du test : 100,0 % ont un historique Git (vue évolutive non masquée), âge médian 84,800 jours, 2,000 commits médians depuis la création.

| Config. | Modèle | AP val. (fusion) | AP | Δ AP vs R0 (p) | AP nouv. / anc. / vraies nouv. | R@10 | R@20 (LOC lues) | R@30 | R@20 nouv. / anc. | Popt |
|---|---|---|---|---|---|---|---|---|---|---|
| R0 | Fusion | 0,551 | 0,604 | — | 0,655 / 0,622 / 0,655 | 0,244 | 0,326 (20,0 %) | 0,465 | 0,462 / 0,301 | 0,675 |
| R0 | LR |  | 0,596 | — | 0,646 / 0,623 / 0,646 | 0,221 | 0,337 (19,8 %) | 0,465 | 0,462 / 0,329 | 0,654 |
| R0 | ET |  | 0,585 | — | 0,632 / 0,608 / 0,632 | 0,221 | 0,360 (19,9 %) | 0,488 | 0,462 / 0,329 | 0,675 |
| R0 | RF |  | 0,609 | — | 0,613 / 0,626 / 0,613 | 0,267 | 0,372 (19,7 %) | 0,465 | 0,462 / 0,370 | 0,679 |
| P1+P2+P3-both | Fusion | 0,539 | 0,618 | +0,014 (0,674) | 0,596 / 0,641 / 0,596 | 0,233 | 0,326 (19,7 %) | 0,453 | 0,385 / 0,315 | 0,675 |
| P1+P2+P3-both | LR |  | 0,606 | +0,010 (0,744) | 0,666 / 0,629 / 0,666 | 0,209 | 0,349 (19,9 %) | 0,453 | 0,462 / 0,342 | 0,664 |
| P1+P2+P3-both | ET |  | 0,621 | +0,035 (0,011) | 0,626 / 0,643 / 0,626 | 0,244 | 0,384 (19,6 %) | 0,465 | 0,462 / 0,370 | 0,686 |
| P1+P2+P3-both | RF |  | 0,621 | +0,011 (0,367) | 0,586 / 0,635 / 0,586 | 0,267 | 0,407 (19,9 %) | 0,488 | 0,462 / 0,384 | 0,697 |
| ref | ManualUp |  | 0,226 | — | 0,260 / 0,224 / 0,260 | 0,256 | 0,349 (19,8 %) | 0,430 | 0,385 / 0,329 | 0,677 |
| ref | CBS+ |  | 0,586 | — | 0,552 / 0,594 / 0,552 | 0,105 | 0,198 (19,3 %) | 0,279 | 0,077 / 0,219 | 0,463 |
| ref | EALR |  | 0,647 | — | 0,681 / 0,647 / 0,681 | 0,198 | 0,326 (19,9 %) | 0,407 | 0,308 / 0,329 | 0,608 |
| ref | LR-AutoSpearman |  | 0,564 | — | 0,526 / 0,575 / 0,526 | 0,186 | 0,279 (19,8 %) | 0,430 | 0,308 / 0,260 | 0,612 |

| Fusion contre ExtraTrees (mêmes entrées) | Δ AP [IC 95 %] (p) |
|---|---|
| R0__Fusion vs ET | +0,019 [-0,032 ; +0,070] (0,456) |
| P1+P2+P3-both__Fusion vs ET | -0,003 [-0,043 ; +0,037] (0,827) |

LR AutoSpearman : variables gardées sur l'entraînement = dit, noc, cbo, lcom, ca, npm, lcom3, loc, moa, cam, ic, avg_cc.

## velocity (test 1.6 : 229 classes, 78 défectueuses ; 20 nouvelles, dont 13 défectueuses ; 19 réellement créées depuis la version précédente, dont 12 défectueuses)

Classes nouvelles du test : 100,0 % ont un historique Git (vue évolutive non masquée), âge médian 104,000 jours, 3,000 commits médians depuis la création.

| Config. | Modèle | AP val. (fusion) | AP | Δ AP vs R0 (p) | AP nouv. / anc. / vraies nouv. | R@10 | R@20 (LOC lues) | R@30 | R@20 nouv. / anc. | Popt |
|---|---|---|---|---|---|---|---|---|---|---|
| R0 | Fusion | 0,767 | 0,607 | — | 0,721 / 0,583 / 0,727 | 0,308 | 0,513 (19,9 %) | 0,679 | 0,385 / 0,569 | 0,790 |
| R0 | LR |  | 0,678 | — | 0,926 / 0,635 / 0,939 | 0,462 | 0,628 (19,6 %) | 0,808 | 0,462 / 0,631 | 0,897 |
| R0 | ET |  | 0,646 | — | 0,778 / 0,596 / 0,789 | 0,462 | 0,654 (19,9 %) | 0,782 | 0,462 / 0,631 | 0,895 |
| R0 | RF |  | 0,611 | — | 0,844 / 0,540 / 0,860 | 0,449 | 0,628 (19,6 %) | 0,795 | 0,462 / 0,646 | 0,895 |
| P1+P2+P3-both | Fusion | 0,864 | 0,612 | +0,005 (0,927) | 0,571 / 0,599 / 0,564 | 0,423 | 0,603 (19,5 %) | 0,795 | 0,462 / 0,600 | 0,893 |
| P1+P2+P3-both | LR |  | 0,570 | -0,107 (0,010) | 0,700 / 0,549 / 0,704 | 0,449 | 0,654 (20,0 %) | 0,795 | 0,385 / 0,646 | 0,894 |
| P1+P2+P3-both | ET |  | 0,664 | +0,018 (0,756) | 0,855 / 0,632 / 0,872 | 0,462 | 0,654 (19,8 %) | 0,795 | 0,462 / 0,631 | 0,893 |
| P1+P2+P3-both | RF |  | 0,604 | -0,006 (0,842) | 0,867 / 0,523 / 0,886 | 0,474 | 0,641 (19,9 %) | 0,782 | 0,462 / 0,631 | 0,888 |
| ref | ManualUp |  | 0,247 | — | 0,521 / 0,226 / 0,504 | 0,423 | 0,615 (19,8 %) | 0,769 | 0,462 / 0,615 | 0,878 |
| ref | CBS+ |  | 0,564 | — | 0,902 / 0,542 / 0,899 | 0,359 | 0,538 (19,5 %) | 0,667 | 0,385 / 0,523 | 0,716 |
| ref | EALR |  | 0,517 | — | 0,802 / 0,511 / 0,796 | 0,256 | 0,500 (18,2 %) | 0,500 | 0,154 / 0,492 | 0,658 |
| ref | LR-AutoSpearman |  | 0,566 | — | 0,849 / 0,544 / 0,811 | 0,385 | 0,628 (19,8 %) | 0,782 | 0,462 / 0,646 | 0,883 |

| Fusion contre ExtraTrees (mêmes entrées) | Δ AP [IC 95 %] (p) |
|---|---|
| R0__Fusion vs ET | -0,039 [-0,120 ; +0,030] (0,254) |
| P1+P2+P3-both__Fusion vs ET | -0,052 [-0,115 ; +0,015] (0,120) |

LR AutoSpearman : variables gardées sur l'entraînement = dit, noc, lcom, ca, ce, npm, dam, moa, cam, cbm, amc, avg_cc.

## log4j (test 1.2 : 205 classes, 189 défectueuses ; 102 nouvelles, dont 94 défectueuses ; 83 réellement créées depuis la version précédente, dont 81 défectueuses)

Classes nouvelles du test : 92,2 % ont un historique Git (vue évolutive non masquée), âge médian 13,200 jours, 1,000 commits médians depuis la création.

| Config. | Modèle | AP val. (fusion) | AP | Δ AP vs R0 (p) | AP nouv. / anc. / vraies nouv. | R@10 | R@20 (LOC lues) | R@30 | R@20 nouv. / anc. | Popt |
|---|---|---|---|---|---|---|---|---|---|---|
| R0 | Fusion | 0,872 | 0,970 | — | 0,983 / 0,964 / 0,988 | 0,471 | 0,608 (19,6 %) | 0,709 | 0,628 / 0,589 | 0,971 |
| R0 | LR |  | 0,969 | — | 0,988 / 0,959 / 0,987 | 0,434 | 0,571 (19,7 %) | 0,661 | 0,606 / 0,526 | 0,930 |
| R0 | ET |  | 0,969 | — | 0,988 / 0,960 / 0,985 | 0,429 | 0,545 (19,5 %) | 0,640 | 0,606 / 0,484 | 0,899 |
| R0 | RF |  | 0,965 | — | 0,983 / 0,956 / 0,979 | 0,418 | 0,524 (19,7 %) | 0,608 | 0,585 / 0,453 | 0,874 |
| P1+P2+P3-both | Fusion | 0,820 | 0,955 | -0,015 (0,055) | 0,988 / 0,937 / 0,987 | 0,466 | 0,614 (19,9 %) | 0,709 | 0,628 / 0,589 | 0,969 |
| P1+P2+P3-both | LR |  | 0,959 | -0,009 (0,000) | 0,981 / 0,948 / 0,987 | 0,418 | 0,556 (19,5 %) | 0,656 | 0,596 / 0,526 | 0,926 |
| P1+P2+P3-both | ET |  | 0,968 | -0,001 (0,557) | 0,986 / 0,961 / 0,984 | 0,429 | 0,540 (19,5 %) | 0,635 | 0,606 / 0,484 | 0,904 |
| P1+P2+P3-both | RF |  | 0,967 | +0,002 (0,200) | 0,985 / 0,956 / 0,981 | 0,418 | 0,529 (19,9 %) | 0,619 | 0,606 / 0,442 | 0,880 |
| ref | ManualUp |  | 0,930 | — | 0,908 / 0,956 / 0,991 | 0,471 | 0,614 (20,0 %) | 0,704 | 0,628 / 0,589 | 0,971 |
| ref | CBS+ |  | 0,963 | — | 0,969 / 0,955 / 0,981 | 0,153 | 0,233 (19,6 %) | 0,286 | 0,223 / 0,232 | 0,415 |
| ref | EALR |  | 0,940 | — | 0,961 / 0,923 / 0,974 | 0,296 | 0,429 (19,3 %) | 0,529 | 0,468 / 0,347 | 0,765 |
| ref | LR-AutoSpearman |  | 0,960 | — | 0,960 / 0,962 / 0,972 | 0,354 | 0,492 (19,8 %) | 0,630 | 0,489 / 0,474 | 0,860 |

| Fusion contre ExtraTrees (mêmes entrées) | Δ AP [IC 95 %] (p) |
|---|---|
| R0__Fusion vs ET | +0,001 [-0,010 ; +0,013] (0,886) |
| P1+P2+P3-both__Fusion vs ET | -0,013 [-0,026 ; -0,001] (0,034) |

LR AutoSpearman : variables gardées sur l'entraînement = noc, lcom, ca, ce, npm, lcom3, dam, moa, mfa, cam, amc, avg_cc.

